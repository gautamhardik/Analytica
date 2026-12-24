#!/bin/sh
# Seeds the warehouse from the SQL dump on the first start of an empty MySQL volume.
set -eu

DB="${MYSQL_DATABASE:-brazilian_ecommerce_dw}"
DUMP="${DUMP_PATH:-/init/dump_brazilian_ecommerce_dw.sql}"

if [ ! -s "$DUMP" ]; then
  echo "[seed] ERROR: $DUMP is missing or empty." >&2
  exit 1
fi
if head -c 60 "$DUMP" | grep -q "git-lfs"; then
  echo "[seed] ERROR: $DUMP is a Git LFS pointer, not the dump. Run 'git lfs pull' and recreate the volume." >&2
  exit 1
fi

# Skipped blocks: rows for the vw_customer_persona view (a view cannot be inserted into) and
# v1.0 personas whose columns no longer match the table (the API loads the current ones).
# Checks are off because the dump lists tables before the ones they reference; the final
# query below verifies what the checks would have.
echo "[seed] Importing the warehouse dump..."
{
  echo "SET SESSION foreign_key_checks=0, unique_checks=0, autocommit=0;"
  awk '
    /^INSERT INTO `(customer_segment_ml|vw_customer_persona)`/ {skip=1}
    skip { if (/;[ \r]*$/) skip=0; next }
    {print}
  ' "$DUMP"
  echo "COMMIT;"
} | MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot "$DB"

ORPHANS=$(MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot -N "$DB" -e "
  SELECT COUNT(*) FROM fact_sales f
  LEFT JOIN dim_customer c USING (customer_key)
  LEFT JOIN dim_product p USING (product_key)
  LEFT JOIN dim_seller s USING (seller_key)
  LEFT JOIN dim_date d ON d.date_key = f.purchase_date_key
  WHERE c.customer_key IS NULL OR p.product_key IS NULL OR s.seller_key IS NULL OR d.date_key IS NULL")
if [ "$ORPHANS" != "0" ]; then
  echo "[seed] ERROR: $ORPHANS sales rows reference missing dimension rows." >&2
  exit 1
fi
# The health check waits for this table. Without it a failed seed would look healthy after the
# automatic restart, because init scripts only run once.
MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql -uroot "$DB" -e "
  CREATE TABLE seed_complete (at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP);
  INSERT INTO seed_complete VALUES ();"
echo "[seed] Done."
