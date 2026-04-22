#!/bin/bash
# setup_cron.sh — Installation du cron job mensuel (AlmaLinux 8 / RHEL-based)
# Usage : bash setup_cron.sh [--venv /chemin/vers/venv] [--email user@alecso.org]

set -e  # Arrêter en cas d'erreur

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"
LOG_FILE="$LOG_DIR/cron_monthly.log"
ROTATE_CONF="/etc/logrotate.d/sciencehub_collecte"

# ── Parsing arguments ──────────────────────────────────────────────
VENV_PATH=""
NOTIFY_EMAIL=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --venv)
            VENV_PATH="$2"
            shift 2
            ;;
        --email)
            NOTIFY_EMAIL="$2"
            shift 2
            ;;
        --help)
            echo "Usage: $0 [--venv /chemin/venv] [--email user@domain]"
            exit 0
            ;;
        *)
            echo "Option inconnue : $1"
            exit 1
            ;;
    esac
done

# ── Configuration Python ───────────────────────────────────────────
if [[ -n "$VENV_PATH" && -f "$VENV_PATH/bin/python" ]]; then
    PYTHON="$VENV_PATH/bin/python"
    echo "✓ Utilisation du venv : $VENV_PATH"
else
    PYTHON="$(which python3 || which python)"
    if [[ ! -x "$PYTHON" ]]; then
        echo "❌ Python introuvable. Installez python3 :"
        echo "   sudo dnf install python3"
        exit 1
    fi
    echo "✓ Utilisation de Python système : $PYTHON"
fi

# ── Préparation logs ───────────────────────────────────────────────
mkdir -p "$LOG_DIR"
touch "$LOG_FILE"
chmod 644 "$LOG_FILE"

# ── Configuration logrotate (optionnel mais recommandé) ─────────────
if [[ ! -f "$ROTATE_CONF" ]]; then
    cat > "$ROTATE_CONF" << EOF
$LOG_FILE {
    monthly
    rotate 12
    compress
    delaycompress
    missingok
    notifempty
    create 644 $(whoami) $(whoami)
}
EOF
    echo "✓ Configuration logrotate créée : $ROTATE_CONF"
fi

# ── Ligne cron avec environnement complet ──────────────────────────
# Cron exécute avec un environnement minimal → on recharge les vars utiles
CRON_LINE="0 2 1 * * PATH=/usr/local/bin:/usr/bin:/bin && \
PYTHONPATH=$SCRIPT_DIR && \
LANG=fr_FR.UTF-8 && \
cd $SCRIPT_DIR && \
$PYTHON collect_monthly.py >> $LOG_FILE 2>&1"

# Ajouter notification email en cas d'échec (si demandé)
if [[ -n "$NOTIFY_EMAIL" ]]; then
    CRON_LINE="$CRON_LINE || echo 'Échec collecte mensuelle' | mail -s '[ALERT] ScienceHub Collecte' $NOTIFY_EMAIL"
fi

echo "════════════════════════════════════════════════════════"
echo "Installation du cron job mensuel — AlmaLinux 8"
echo "════════════════════════════════════════════════════════"
echo "📅 Exécution : 1er de chaque mois à 02:00"
echo "🐍 Python    : $PYTHON"
echo "📁 Script    : $SCRIPT_DIR/collect_monthly.py"
echo "📝 Logs      : $LOG_FILE"
echo "🔄 Rotation  : $ROTATE_CONF"
[[ -n "$NOTIFY_EMAIL" ]] && echo "📧 Alertes   : $NOTIFY_EMAIL"
echo ""
echo "Commande cron installée :"
echo "$CRON_LINE"
echo ""

# ── Installation dans crontab (sans duplication) ───────────────────
# Sauvegarde l'ancien crontab
crontab -l 2>/dev/null > "${LOG_DIR}/crontab.backup.$(date +%Y%m%d_%H%M%S)" || true

# Ajoute la nouvelle ligne en évitant les doublons
(crontab -l 2>/dev/null | grep -v "collect_monthly.py" || true; echo "$CRON_LINE") | crontab -

echo "✓ Cron job installé avec succès"
echo ""

# ── Vérification SELinux (information uniquement) ──────────────────
if command -v getenforce &> /dev/null; then
    SELINUX_STATUS=$(getenforce)
    echo "🔒 SELinux : $SELINUX_STATUS"
    if [[ "$SELINUX_STATUS" == "Enforcing" ]]; then
        echo "⚠️  Si le cron échoue, vérifiez les contextes SELinux :"
        echo "   # Autoriser l'écriture dans logs/"
        echo "   sudo semanage fcontext -a -t var_log_t '$LOG_DIR(/.*)?'"
        echo "   sudo restorecon -Rv $LOG_DIR"
        echo ""
        echo "   # Ou tester en mode permissif temporairement :"
        echo "   sudo setenforce 0   # ⚠️ À ne faire qu'en test !"
    fi
fi

# ── Vérification finale ────────────────────────────────────────────
echo "🔍 Vérification :"
crontab -l | grep "collect_monthly" || echo "❌ Cron job non trouvé !"

echo ""
echo "🧪 Test manuel du script (sans cron) :"
echo "   cd $SCRIPT_DIR && $PYTHON collect_monthly.py --dry-run --skip-pipeline"
echo ""
echo "✅ Installation terminée !"