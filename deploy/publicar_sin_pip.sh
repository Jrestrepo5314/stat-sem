#!/usr/bin/env bash
# Publica la app en sem.jarestrepo.com SIN tocar las librerías del servidor (no corre pip install).
# Úselo cuando el cambio no añade dependencias: evita que una actualización de pandas, scipy o semopy cambie cifras.
#   & "C:\Program Files\Git\bin\bash.exe" /c/dev/stat-sem/deploy/publicar_sin_pip.sh
# Hace respaldo en el servidor, sube, reinicia y comprueba. Si la comprobación falla, restaura el respaldo.
set -euo pipefail
cd "$(dirname "$0")/.."

VPS="${VPS:-tutor-vps}"
RAIZ=/opt/stat-sem
SELLO=$(date +%Y%m%d_%H%M)
RESPALDO=/root/stat-sem_respaldo_$SELLO.tar.gz

echo "1/6 Pruebas del servidor y de la pantalla ..."
(cd backend && python -m pytest tests -q 2>&1 | tail -1)
(cd frontend && npx vitest run --silent >/dev/null && npx tsc -b && echo "   pantalla: pruebas y tipos bien")

echo "2/6 Compilando la pantalla ..."
(cd frontend && npx vite build --logLevel warn)

echo "3/6 Respaldo en el servidor ($RESPALDO) ..."
ssh "$VPS" "cd $RAIZ && tar -czf $RESPALDO --exclude='backend/data/sesiones' --exclude='__pycache__' backend/app backend/scripts backend/tests backend/data/ejemplos frontend/dist && ls -la $RESPALDO | awk '{print \"   \" \$5 \" bytes\"}'"

echo "4/6 Subiendo ..."
PAQUETE=$(mktemp -t stat-sem-XXXX.tar.gz)
tar -czf "$PAQUETE" --exclude='backend/data/sesiones' --exclude='__pycache__' --exclude='.pytest_cache' \
  backend/app backend/scripts backend/tests backend/requirements.txt backend/data/ejemplos frontend/dist deploy README.md
scp -q "$PAQUETE" "$VPS:/tmp/stat-sem.tar.gz"
rm -f "$PAQUETE"

echo "5/6 Instalando (sin pip) y reiniciando ..."
ssh "$VPS" "set -e; cd $RAIZ; rm -rf frontend/dist backend/app/analisis/__pycache__; tar -xzf /tmp/stat-sem.tar.gz; rm -f /tmp/stat-sem.tar.gz; chown -R root:root backend/app backend/scripts backend/tests frontend deploy; chown -R statsem:statsem backend/data; systemctl restart stat-sem"

echo "6/6 Comprobando en el servidor ..."
SALIDA=$(ssh "$VPS" 'for i in $(seq 1 30); do curl -fsS -H "X-Cliente: publicar" http://127.0.0.1:8789/api/salud >/dev/null 2>&1 && break; sleep 2; done
  echo "activo=$(systemctl is-active stat-sem)"
  echo "salud=$(curl -s -o /dev/null -w "%{http_code}" -H "X-Cliente: publicar" http://127.0.0.1:8789/api/salud)"
  ID=$(curl -s -X POST -H "X-Cliente: publicar" http://127.0.0.1:8789/api/datasets/ejemplo/gar03 | sed -n "s/.*\"id\":\"\([^\"]*\)\".*/\1/p")
  for p in graficos:"{\"variables\":[\"ventas\"]}" proporcion_una_muestra:"{\"variable\":\"vende_en_linea\",\"valor_exito\":\"1\"}" anova_dos_factores:"{\"dependiente\":\"madurez\",\"factor_a\":\"tamano\",\"factor_b\":\"vende_en_linea\"}" wilcoxon:"{\"pares\":[[\"ventas\",\"ln_ventas\"]]}" mann_whitney:"{\"variables\":[\"ventas\"],\"grupo\":\"vende_en_linea\",\"grupo1\":\"1\",\"grupo2\":\"2\"}"; do
    n=${p%%:*}; cuerpo=${p#*:}
    echo "$n=$(curl -s -o /dev/null -w "%{http_code}" -X POST -H "X-Cliente: publicar" -H "Content-Type: application/json" -d "$cuerpo" http://127.0.0.1:8789/api/datasets/$ID/analisis/$n)"
  done
  curl -s -X DELETE -H "X-Cliente: publicar" http://127.0.0.1:8789/api/datasets/$ID >/dev/null' || true)
echo "$SALIDA" | sed 's/^/   /'
if [ -z "$SALIDA" ]; then echo "   No pude comprobar (sin respuesta por ssh). No restauro nada: revise https://sem.jarestrepo.com"; exit 2; fi
if echo "$SALIDA" | grep -q "activo=active" && [ "$(echo "$SALIDA" | grep -c "=200")" -ge 6 ]; then
  echo "LISTO. Publicado en https://sem.jarestrepo.com (respaldo: $RESPALDO)"
else
  echo "   ✗ La comprobación falló. Restaurando el respaldo ..."
  ssh "$VPS" "cd $RAIZ && rm -rf frontend/dist backend/app && tar -xzf $RESPALDO && chown -R statsem:statsem backend/data && systemctl restart stat-sem && sleep 6 && systemctl is-active stat-sem"
  echo "   Restaurado lo anterior. Nada quedó publicado."
  exit 1
fi
