FROM python:3.12-slim

# Sécurité : aucune installation de curl, wget ou netcat ; désactivation du cache pip et bytecode
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Création d'un groupe et d'un utilisateur non-root dédié (agentuser)
RUN groupadd --gid 10001 agentuser && \
    useradd --uid 10001 --gid agentuser --shell /bin/sh --create-home agentuser && \
    mkdir -p /workspace/output && \
    chown -R agentuser:agentuser /workspace

WORKDIR /workspace

USER agentuser

CMD ["sleep", "infinity"]
