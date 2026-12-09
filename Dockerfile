FROM python:3.12-slim
WORKDIR /app
COPY arandu ./arandu
COPY examples ./examples
CMD ["python", "-m", "arandu", "demo"]
