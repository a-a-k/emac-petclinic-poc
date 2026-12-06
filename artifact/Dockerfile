FROM scratch AS replay
ADD runtime/python-linux-amd64.tar.gz /
ENV PATH=/usr/local/bin:/usr/local/sbin:/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/petclinic
COPY LICENSE LICENSE
COPY source/experiment/ experiment/
COPY source/results/ results/
COPY evidence/ evidence/
COPY source/vendor/application-signals-demo/ vendor/application-signals-demo/
COPY source/compose.yaml compose.yaml
ENTRYPOINT ["python", "experiment/scripts/replay_recorded.py"]
CMD ["demo"]

FROM scratch AS live
ADD runtime/engine-linux-amd64.tar.gz /
ENV PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/petclinic
COPY LICENSE LICENSE
COPY source/experiment/ experiment/
COPY source/compose.yaml compose.yaml
COPY runtime/runtime-images.env experiment/runtime-images.env
COPY runtime/services.tar.gz /opt/runtime/services.tar.gz
COPY start-live.sh /usr/local/bin/start-live.sh
COPY source/vendor/application-signals-demo/LICENSE source/vendor/application-signals-demo/NOTICE source/vendor/application-signals-demo/THIRD_PARTY_LICENSES /opt/petclinic/licenses/upstream/
VOLUME ["/var/lib/docker"]
ENTRYPOINT ["/bin/sh", "/usr/local/bin/start-live.sh"]
CMD ["pilot"]
