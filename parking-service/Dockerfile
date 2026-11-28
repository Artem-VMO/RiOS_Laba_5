FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY generate.sh .
COPY parking.proto .
COPY server.py .
RUN chmod +x generate.sh
CMD ./generate.sh && python server.py
