FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home crm
COPY --chown=crm:crm . .
RUN mkdir -p collected && chown crm:crm collected
USER crm
CMD ["sh","-ec","python manage.py migrate --noinput && python manage.py collectstatic --noinput && exec waitress-serve --listen=0.0.0.0:8126 config.wsgi:application"]

