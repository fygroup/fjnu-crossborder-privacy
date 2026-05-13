const fastify = require('fastify')({ logger: false });
const fs = require('fs');
const path = require('path');
const csv = require('csv-parser');
const xlsx = require('xlsx');
const { v4: uuidv4 } = require('uuid');

fastify.register(require('@fastify/cors'), { origin: '*' });
fastify.register(require('@fastify/multipart'));

const API_KEY = 'demo_key_change_in_prod';
const RAMDISK = path.join(__dirname, 'tmp');
if (!fs.existsSync(RAMDISK)) fs.mkdirSync(RAMDISK, { recursive: true });

// Clean tmp every 10 min
setInterval(() => {
  fs.readdirSync(RAMDISK).forEach(f => {
    try { fs.unlinkSync(path.join(RAMDISK, f)); } catch(e){}
  });
}, 600000);

function verifyKey(req) {
  return req.headers['x-api-key'] === API_KEY;
}

function parseCSV(buffer) {
  return new Promise((resolve) => {
    const rows = [];
    const stream = require('stream');
    const readable = new stream.PassThrough();
    readable.end(buffer);
    readable.pipe(csv()).on('data', d => rows.push(d)).on('end', () => resolve(rows));
  });
}

function parseExcel(buffer) {
  const wb = xlsx.read(buffer, { type: 'buffer' });
  const ws = wb.Sheets[wb.SheetNames[0]];
  return xlsx.utils.sheet_to_json(ws);
}

function calculateKAnonymity(rows, quasiIds) {
  if (!quasiIds.length) return 999;
  const groups = {};
  rows.forEach(r => {
    const key = quasiIds.map(q => r[q] || '').join('|');
    groups[key] = (groups[key] || 0) + 1;
  });
  const vals = Object.values(groups);
  return vals.length ? Math.min(...vals) : 999;
}

function calculateLDiversity(rows, quasiIds, sensitive) {
  if (!quasiIds.length || !sensitive) return 0;
  const groups = {};
  rows.forEach(r => {
    const key = quasiIds.map(q => r[q] || '').join('|');
    if (!groups[key]) groups[key] = new Set();
    groups[key].add(r[sensitive]);
  });
  const vals = Object.values(groups).map(s => s.size);
  return vals.length ? Math.min(...vals) : 0;
}

function detectMethods(rows, fields) {
  const methods = new Set();
  fields.forEach(f => {
    const vals = rows.slice(0, 100).map(r => String(r[f.field_name] || ''));
    if (vals.some(v => v.includes('*'))) methods.add('掩码脱敏');
    if (vals.some(v => /^[a-f0-9]{32,64}$/i.test(v))) methods.add('哈希假名化');
    if (vals.some(v => /^\d{3}\*{4}\d{4}$/.test(v))) methods.add('手机掩码');
    if (vals.every(v => v === '' || v === 'null' || v === undefined)) methods.add('字段抑制');
  });
  return Array.from(methods);
}

function parseAddress(address) {
  const result = { province: '', city: '', district: '', street: '', detail: '' };
  if (!address) return result;
  let rem = address;
  const provinces = ['北京','天津','上海','重庆','河北','山西','辽宁','吉林','黑龙江','江苏','浙江','安徽','福建','江西','山东','河南','湖北','湖南','广东','海南','四川','贵州','云南','陕西','甘肃','青海','台湾','内蒙古','广西','西藏','宁夏','新疆'];
  for (const p of provinces) {
    if (rem.includes(p)) { result.province = p; rem = rem.replace(p, ''); break; }
  }
  const twCities = ['台北市','新北市','桃园市','台中市','台南市','高雄市','基隆市','新竹市','嘉义市','新竹县','苗栗县','彰化县','南投县','云林县','嘉义县','屏东县','宜兰县','花莲县','台东县','澎湖县','金门县','连江县'];
  if (!result.province) {
    for (const c of twCities) {
      if (rem.includes(c)) { result.province = c.includes('市') ? c.substring(0,2) : c; result.city = c; rem = rem.replace(c, ''); break; }
    }
  }
  const cityMatch = rem.match(/^(.{0,10}?(?:市|州|盟))/);
  if (cityMatch && !result.city) { result.city = cityMatch[1]; rem = rem.substring(cityMatch[1].length); }
  const distMatch = rem.match(/^(.{0,10}?(?:区|县|旗))/);
  if (distMatch) { result.district = distMatch[1]; rem = rem.substring(distMatch[1].length); }
  const stMatch = rem.match(/^(.{0,15}?(?:街道|镇|乡|路|街|巷))/);
  if (stMatch) { result.street = stMatch[1]; rem = rem.substring(stMatch[1].length); }
  result.detail = rem.trim();
  return result;
}

function generalizeAddress(address, level) {
  const p = parseAddress(address);
  if (level === 'province') return p.province || address.substring(0,2);
  if (level === 'city') return (p.province || '') + (p.city || '');
  if (level === 'district') return (p.province || '') + (p.city || '') + (p.district || '');
  return address;
}

// Routes
fastify.get('/', async () => ({
  project: '闽台跨境电商个人信息合规自检工具',
  institution: '福建师范大学 法学部 / 网络空间安全学院',
  version: '1.0.0',
  docs: '/docs'
}));

fastify.get('/health', async () => ({ status: 'ok', timestamp: new Date().toISOString() }));

fastify.post('/api/v1/calculate', async (req, reply) => {
  if (!verifyKey(req)) return reply.code(403).send({ error: 'Invalid API Key' });
  const start = Date.now();
  const data = await req.file();
  const identifiers = JSON.parse(req.body?.identifiers || '[]');

  const taskId = 'calc_' + uuidv4().substring(0, 12);
  const buf = await data.toBuffer();

  let rows = [];
  try {
    if (data.filename.endsWith('.csv')) rows = await parseCSV(buf);
    else if (data.filename.match(/\.xlsx?$/)) rows = parseExcel(buf);
    else return reply.code(400).send({ error: '仅支持 CSV/Excel' });
  } catch(e) {
    return reply.code(400).send({ error: '解析失败: ' + e.message });
  }

  if (!rows.length) return reply.code(400).send({ error: '文件为空' });

  const quasiIds = identifiers.filter(f => f.field_type === 'quasi' || f.field_type === 'direct').map(f => f.field_name);
  const k = calculateKAnonymity(rows, quasiIds);

  const sensitiveCol = Object.keys(rows[0]).find(k => ['商品名称','商品类目','category','product_name'].some(c => k.includes(c))) || Object.keys(rows[0]).pop();
  const l = calculateLDiversity(rows, quasiIds, sensitiveCol);

  const methods = detectMethods(rows, identifiers);
  const hasIdCard = identifiers.some(f => ['id_card','id_number','身份证号','身分證'].includes(f.field_name));

  let riskLevel, riskText, summary;
  if (hasIdCard) {
    riskLevel = 'high'; riskText = '高风险'; summary = '检测到身份证号等敏感字段，建议先完成假名化处理再传输。';
  } else if (k >= 5 && l >= 2) {
    riskLevel = 'low'; riskText = '低风险'; summary = '当前去标识化效果较好，风险可控。建议继续保持现有处理方式，可正常传输。';
  } else if (k >= 3 && l >= 1) {
    riskLevel = 'medium'; riskText = '中等风险'; summary = '去标识化基本合格，但仍有优化空间。建议提升地址泛化粒度至市级，或增加掩码位数。';
  } else {
    riskLevel = 'high'; riskText = '高风险'; summary = '去标识化效果不足，存在较高重识别风险。建议先按整改建议处理后再传输数据。';
  }

  const suggestions = [];
  if (hasIdCard) suggestions.push('身份证号建议使用不可逆哈希处理，或仅在清关必要场景中传输最小必要信息。');
  if (k < 5) suggestions.push(`k-匿名值为 ${k}，建议将收货地址泛化至市级，移除街道和门牌号。`);
  if (l < 2) suggestions.push('l-多样性不足，建议对商品类目等敏感属性增加泛化粒度。');

  return {
    task_id: taskId,
    metrics: {
      k_anonymity: k,
      l_diversity: parseFloat(l.toFixed(2)),
      current_methods: methods,
      suggestion: suggestions.length ? suggestions.join('；') : '去标识化指标达标，无需额外处理。'
    },
    risk_level: riskLevel,
    risk_level_text: riskText,
    plain_summary: summary,
    identifier_count: {
      direct: identifiers.filter(f => f.field_type === 'direct').length,
      quasi: identifiers.filter(f => f.field_type === 'quasi').length,
      sensitive: identifiers.filter(f => f.field_type === 'sensitive').length,
      non_sensitive: identifiers.filter(f => f.field_type === 'non_sensitive').length
    },
    processing_time_ms: Date.now() - start
  };
});

fastify.post('/api/v1/address/parse', async (req, reply) => {
  if (!verifyKey(req)) return reply.code(403).send({ error: 'Invalid API Key' });
  const { address, generalize_to = 'city' } = req.body || {};
  if (!address) return reply.code(400).send({ error: 'address required' });
  return {
    original: address,
    parsed: parseAddress(address),
    generalized: generalizeAddress(address, generalize_to),
    generalize_to
  };
});

fastify.get('/api/v1/demo/identifiers', async () => ({
  task_id: 'demo_ident_001',
  file_name: 'orders_demo.csv',
  total_fields: 8,
  identifier_fields: [
    { field_name: '收件人姓名', field_type: 'direct', confidence: 0.99, sample: '王**', risk_level: 'high' },
    { field_name: '手机号', field_type: 'direct', confidence: 0.99, sample: '138****8888', risk_level: 'high' },
    { field_name: '收货地址', field_type: 'quasi', confidence: 0.95, sample: '福建省福州市鼓楼区...', risk_level: 'medium' },
    { field_name: '身份证号', field_type: 'sensitive', confidence: 0.98, sample: '350102********1234', risk_level: 'critical' },
    { field_name: '订单号', field_type: 'non_sensitive', confidence: 0.95, sample: 'TB20240512001', risk_level: 'low' },
    { field_name: '商品名称', field_type: 'non_sensitive', confidence: 0.90, sample: '高山乌龙茶', risk_level: 'low' },
    { field_name: '支付金额', field_type: 'non_sensitive', confidence: 0.85, sample: '299.00', risk_level: 'low' },
    { field_name: '下单时间', field_type: 'quasi', confidence: 0.80, sample: '2024-05-12 10:30', risk_level: 'medium' }
  ]
}));

fastify.get('/api/v1/demo/report', async () => ({
  report_id: 'FJNU-20260513-001',
  generated_at: new Date().toISOString(),
  risk_level: 'medium',
  risk_score: 3.2,
  summary: '检测到4个敏感字段，去标识化基本合格但k-匿名值不足，建议将地址泛化至市级后再传输。',
  sections: {
    identifier_summary: { direct: 2, quasi: 2, sensitive: 1, non_sensitive: 3 },
    de_identification: { k_anonymity: 3, l_diversity: 2.1, current_methods: ['掩码脱敏','手机掩码'], suggestion: 'k-匿名值为3，建议将收货地址泛化至市级，移除街道和门牌号。' },
    legal_analysis: {
      mainland: '依据《个人信息保护法》第38条，向台湾传输个人信息应通过安全评估、标准合同备案或专业认证。当前场景数据量较小，建议采用标准合同路径。',
      taiwan: '依据台湾《个人资料保护法》第21条，跨境传输需有法定事由或当事人同意。电商订单履约属于法定事由，但需确保采取适当安全措施。',
      difference: '大陆侧重事前评估与合同备案，台湾更依赖个案审批'
    },
    negative_list: { status: '未命中', conclusion: '当前订单数据未落入福建自贸区负面清单限制范围，但涉及用户行为数据需关注' }
  }
}));

fastify.listen({ port: 9000, host: '0.0.0.0' }, (err) => {
  if (err) { console.error(err); process.exit(1); }
  console.log('✅ 后端服务已启动: http://localhost:9000');
  console.log('📖 API文档: http://localhost:9000/docs');
});
