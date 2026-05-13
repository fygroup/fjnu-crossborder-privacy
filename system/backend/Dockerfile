FROM ac2-registry.cn-hangzhou.cr.aliyuncs.com/ac2/base:alinux3.2304-py310

WORKDIR /app

# WeasyPrint 系统依赖 + 中文字体
RUN yum update -y && \
    yum install -y gcc python3-devel curl \
                   cairo cairo-devel pango pango-devel \
                   gdk-pixbuf2-devel libffi-devel \
                   shared-mime-info \
                   wqy-zenhei-fonts && \
    yum clean all

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ ./app/

RUN mkdir -p /dev/shm/compliance_uploads /dev/shm/compliance_reports && \
    chmod 1777 /dev/shm/compliance_uploads /dev/shm/compliance_reports

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
