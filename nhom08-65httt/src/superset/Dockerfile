FROM apache/superset:4.1.2

USER root

RUN pip install --no-cache-dir psycopg2-binary

COPY superset_config.py /app/pythonpath/superset_config.py
COPY bootstrap_bi.py /app/bootstrap_bi.py
COPY entrypoint.sh /app/entrypoint.sh

RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod 0755 /app/entrypoint.sh

ENV SUPERSET_CONFIG_PATH=/app/pythonpath/superset_config.py

USER superset

ENTRYPOINT ["/app/entrypoint.sh"]
