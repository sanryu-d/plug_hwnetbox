ARG NETBOX_IMAGE=netboxcommunity/netbox:v4.7.8@sha256:47211a3e66519a48262ad8260457cc9b873d1d64bbf841922c5d77296c75e716
FROM ${NETBOX_IMAGE}
COPY pyproject.toml /tmp/hardware-stock/
COPY netbox_hardware_stock/ /tmp/hardware-stock/netbox_hardware_stock/
RUN uv pip install --python /opt/netbox/venv/bin/python --no-deps /tmp/hardware-stock
COPY dev/plugins.py /etc/netbox/config/plugins.py
