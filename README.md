# PS5 stock monitor

Checks PlayStation Direct US every five minutes using GitHub Actions. Sends Gmail SMTP alerts for explicitly available products, including products available on the first successful scan. No automatic purchasing.

## Setup
Create repository Actions secrets SMTP_USER (sending Gmail address), SMTP_PASSWORD (Google app password), and ALERT_RECIPIENTS (comma-separated recipient addresses). Never commit credentials. Open Actions > PS5 stock monitor > Run workflow. Select test_email to test delivery, then run with it unchecked to test stock detection. Inspect logs and compare detected products with the live website. Ensure workflow permissions and branch rules permit state commits.

## Limitations
Stock detection is a heuristic and has not been validated against the live rendered Sony page. Runner access may be blocked; do not bypass access controls. Check applicable site terms and rate limits. Unknown statuses do not overwrite known states. If email succeeds but state commit fails, duplicate alerts may occur. Scheduled runs can be delayed or dropped and may be disabled after 60 days of repository inactivity. Disable the workflow to stop monitoring.
