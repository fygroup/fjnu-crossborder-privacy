"""法规 RAG 问答:BM25 检索 + 智谱 GLM-4 生成。无 LLM Key 时退路到模板拼接。"""
from __future__ import annotations
import json
import os
from typing import Dict, List, Optional

import jieba
from rank_bm25 import BM25Okapi


PRESET_QUESTIONS = [
    "我的订单数据传给台湾仓库要不要申请安全评估?",
    "客户手机号脱敏成 138****8888 算合规吗?",
    "数据量多少算重要数据?",
    "台湾接收方应该签什么合同?",
    "什么场景下必须做个人信息保护影响评估(PIA)?",
    "PIPL 第38条的三条路径如何选择?",
    "敏感个人信息和一般个人信息处理有什么区别?",
    "委托台湾物流商履约,需要单独同意吗?",
    "标准合同(SCC)备案到哪个部门?",
    "k-匿名值达到多少算合规?",
    "员工 HR 数据跨境给台湾分公司,合法吗?",
    "未成年人订单数据怎么处理?",
]


def _tokenize(text: str) -> List[str]:
    return [t.strip() for t in jieba.lcut(text) if t.strip()]


def _load_laws() -> List[Dict]:
    path = os.path.join(os.path.dirname(__file__), "knowledge", "laws.json")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class QARag:
    def __init__(self):
        self.laws = _load_laws()
        self.corpus = [
            _tokenize(law["text"] + " " + law.get("summary", "") + " " + " ".join(law.get("topics", [])))
            for law in self.laws
        ]
        self.bm25 = BM25Okapi(self.corpus)

    def retrieve(self, question: str, top_k: int = 5) -> List[Dict]:
        tokens = _tokenize(question)
        scores = self.bm25.get_scores(tokens)
        ranked = sorted(
            zip(self.laws, scores), key=lambda x: x[1], reverse=True
        )[:top_k]
        return [
            {**law, "score": float(score)} for law, score in ranked if score > 0
        ]

    def ask(self, question: str, session_id: Optional[str] = None) -> Dict:
        hits = self.retrieve(question, top_k=5)
        citations = [
            {"law": h["law"], "article": h["article"], "text": h["text"]}
            for h in hits[:3]
        ]

        api_key = os.getenv("LLM_API_KEY", "").strip()
        if api_key:
            try:
                return {
                    "answer": self._llm_answer(question, hits, api_key),
                    "citations": citations,
                    "comparison": self._compare(hits),
                    "session_id": session_id or "default",
                    "mode": "llm",
                }
            except Exception as e:
                return {
                    **self._template_answer(question, hits),
                    "session_id": session_id or "default",
                    "mode": f"fallback (LLM error: {str(e)[:80]})",
                    "citations": citations,
                }

        result = self._template_answer(question, hits)
        result.update({"citations": citations, "session_id": session_id or "default", "mode": "fallback"})
        return result

    def preset_questions(self) -> List[str]:
        return list(PRESET_QUESTIONS)

    def rebuild(self) -> None:
        """重新加载法规文件并重建 BM25 索引"""
        self.laws = _load_laws()
        self.corpus = [
            _tokenize(law["text"] + " " + law.get("summary", "") + " " + " ".join(law.get("topics", [])))
            for law in self.laws
        ]
        self.bm25 = BM25Okapi(self.corpus)

    def _llm_answer(self, question: str, hits: List[Dict], api_key: str) -> str:
        from openai import OpenAI

        base_url = os.getenv("LLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4/")
        model = os.getenv("LLM_MODEL", "glm-4-flash")
        client = OpenAI(api_key=api_key, base_url=base_url)

        retrieved = "\n\n".join(
            f"【{h['law']} {h['article']}】{h['text']}" for h in hits[:5]
        )
        prompt = (
            "你是闽台跨境电商合规咨询助手,基于以下法规条款回答用户问题。\n"
            "要求:\n"
            "1. 必须引用条文编号(如 PIPL 第40条),严禁编造法规\n"
            "2. 若涉及两岸法规,给出对比说明\n"
            "3. 给出 3 步可操作的建议\n"
            "4. 控制在 300 字以内\n\n"
            f"【参考法规】\n{retrieved}\n\n"
            f"【用户问题】\n{question}\n\n"
            "【输出】"
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=600,
        )
        return resp.choices[0].message.content.strip()

    def _template_answer(self, question: str, hits: List[Dict]) -> Dict:
        if not hits:
            return {
                "answer": "未在内置法规库中检索到直接相关条款,建议联系合规法务进一步咨询。",
                "comparison": {"mainland": "", "taiwan": ""},
            }
        # 退路答案:把 Top3 条款做结构化拼接
        head = f"针对您的问题「{question}」,我们检索到以下相关条款:\n\n"
        body = "\n\n".join(
            f"📜 《{h['law']}》{h['article']}:{h.get('summary', '') or h['text'][:80]}…"
            for h in hits[:3]
        )
        tail = (
            "\n\n💡 实操建议(3 步):\n"
            "1. 评估数据是否包含 PIPL 第28条敏感个人信息;\n"
            "2. 按 PIPL 第38条三选一路径选择评估/认证/标准合同;\n"
            "3. 对接收方完成 PIA 并保留同意书。\n"
            "\n(当前为本地法规检索模式,接入 GLM-4 后可获得更精细回答)"
        )
        return {
            "answer": head + body + tail,
            "comparison": self._compare(hits),
        }

    def _compare(self, hits: List[Dict]) -> Dict[str, str]:
        m = next((h for h in hits if h.get("scope") == "mainland"), None)
        t = next((h for h in hits if h.get("scope") == "taiwan"), None)
        return {
            "mainland": f"《{m['law']}》{m['article']}:{m.get('summary', '')[:100]}" if m else "",
            "taiwan": f"《{t['law']}》{t['article']}:{t.get('summary', '')[:100]}" if t else "",
        }
