FROM debian:trixie-slim
RUN apt-get update -qq && \
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends slurm-wlm munge >/dev/null
COPY slurm.conf cgroup.conf /etc/slurm/
COPY start.sh /usr/local/bin/start
RUN dd if=/dev/urandom of=/etc/munge/munge.key bs=1024 count=1 2>/dev/null && \
    chown munge:munge /etc/munge/munge.key && chmod 400 /etc/munge/munge.key
CMD ["start"]
