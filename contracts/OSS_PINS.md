# OSS pins (verified freeze)
fastapi 0.168.4 MIT, pydantic 2.14.4 MIT, networkx 3.7 BSD-3, sqlalchemy 2.1.10 MIT, alembic 1.20.1 MIT, psycopg 3.3.11 LGPL-3, nornir 3.6.1 Apache-2, netmiko 4.8.0 MIT, nornir-netmiko 1.1.0 Apache-2, textfsm 2.1.0 Apache-2, ntc-templates 9.4.1 Apache-2, paramiko 5.1.0 LGPL-2.1, pytest 9.2.0 MIT, cytoscape 3.35.1 MIT, postgresql 18 PostgreSQL License, nginx 1.30 BSD-2, python 3.13 PSF.
Gateway fix plan: publish only 127.0.0.1 gateway; internal network blocks port publish -> use separate edge network for gateway + internal for api/db/worker, verify on VM106.
