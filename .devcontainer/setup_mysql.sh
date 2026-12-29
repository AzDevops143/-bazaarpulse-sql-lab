#!/usr/bin/env bash
set -euo pipefail

echo "==> Installing real MySQL 8.0 Server & Client for BazaarPulse Lab..."
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq mysql-server

echo "==> Starting MySQL 8.0 service..."
sudo service mysql start

echo "==> Loading BazaarPulse schema & 31,012-row dataset..."
sudo mysql < sql/01_schema.sql
sudo mysql < sql/02_seed_data.sql

# Grant passwordless TCP + socket access for the devcontainer user
sudo mysql -e "CREATE USER IF NOT EXISTS 'vscode'@'localhost' IDENTIFIED WITH mysql_native_password BY ''; GRANT ALL PRIVILEGES ON *.* TO 'vscode'@'localhost' WITH GRANT OPTION; CREATE USER IF NOT EXISTS 'vscode'@'127.0.0.1' IDENTIFIED WITH mysql_native_password BY ''; GRANT ALL PRIVILEGES ON *.* TO 'vscode'@'127.0.0.1' WITH GRANT OPTION; FLUSH PRIVILEGES;"

echo "==> Verifying loaded row count & MySQL version..."
sudo mysql -N -B -e "SELECT VERSION();"
TOTAL=$(sudo mysql -N -B -e "USE bazaarpulse_lab; SELECT (SELECT COUNT(*) FROM customers)+(SELECT COUNT(*) FROM shop_orders)+(SELECT COUNT(*) FROM order_items)+(SELECT COUNT(*) FROM policy_rules)+(SELECT COUNT(*) FROM helpdesk_tickets)+(SELECT COUNT(*) FROM defect_tags)+(SELECT COUNT(*) FROM ticket_qa_reviews);")
echo "==> Ready! Loaded $TOTAL rows into database 'bazaarpulse_lab'."
echo "==> Run: mysql bazaarpulse_lab"
