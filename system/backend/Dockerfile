FROM ac2-registry.cn-hangzhou.cr.aliyuncs.com/ac2/base:alinux3.2304-py310

WORKDIR /app

# WeasyPrint 系统依赖 + 中文字体
RUN yum update -y && \
    yum install -y gcc python3-devel curl \
    cairo cairo-devel pango pango-devel \
    gdk-pixbuf2-devel libffi-devel \
    shared-mime-info \
    fontconfig \
    && yum clean all

# 安装中文字体(优先从 Alinux 源安装，无包则手动下载)
RUN (yum install -y google-noto-sans-cjk-ttc-fonts || \
     (mkdir -p /usr/share/fonts/wqy && \
      curl -fsSL --retry 3 --connect-timeout 30 \
      -o /usr/share/fonts/wqy/wqy-zenhei.ttc \
      https://raw.githubusercontent.com/wqy/wqy-zenhei/master/wqy-zenhei.ttc)) && \
    fc-cache -fv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN mkdir -p /dev/shm/compliance_uploads /dev/shm/compliance_reports && \
    chmod 1777 /dev/shm/compliance_uploads /dev/shm/compliance_reports

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
