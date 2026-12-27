#!/bin/sh
# The host name says which half of the cluster this is.
mkdir -p /run/munge /var/spool/slurmctld /var/spool/slurmd
chown munge:munge /run/munge
su -s /bin/sh munge -c munged
if [ "$(hostname)" = head ]; then
	exec slurmctld -D
fi
exec slurmd -D
