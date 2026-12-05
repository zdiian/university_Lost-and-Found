FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt .
# Use the official universal Connector/Python wheel on each Docker architecture.
RUN pip install --no-cache-dir --disable-pip-version-check \
    'mysql-connector-python @ https://files.pythonhosted.org/packages/38/55/4ebb602d270108ea6e81ccdfe4aa0a511fedffdc3ef6c193ac9ff76402fe/mysql_connector_python-9.7.0-py2.py3-none-any.whl#sha256=af80b1e7179d5c2d983cf62470ad9b134a7e9ef05cf31108ae587f15873530cc' \
    -r requirements.txt

COPY backend/app app
COPY database/migrations migrations
COPY deploy/init-db.py .

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
