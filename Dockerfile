FROM mcr.microsoft.com/playwright/python:v1.52.0-noble
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /work && chown pwuser:pwuser /work
COPY bridge.py sources.json ./
COPY jobs/ ./jobs/
COPY uploads/ ./uploads/
USER pwuser
ENV HOME=/home/pwuser
ENTRYPOINT ["python","/app/bridge.py"]
CMD ["--job","/app/jobs/request.json","--out","/work/result"]
