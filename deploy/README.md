# Deploying GoPhish locally

This brings up a local [GoPhish](https://getgophish.com/) server so you can run the full
`phish-aware` simulation end-to-end against real infrastructure.

## Prerequisites

- Docker + Docker Compose

## Steps

```bash
cd deploy
docker compose up -d

# On first launch, GoPhish prints a random initial admin password to its logs:
docker compose logs gophish | grep -i "please login"
```

1. Open the admin UI at **https://localhost:3333** (accept the self-signed cert warning).
2. Log in as `admin` with the password from the logs; set a new password when prompted.
3. Go to **Account Settings** and copy your **API Key**.
4. In the project root, configure `phish-aware`:

   ```bash
   phish-aware init                       # writes config.yaml, .env, authorization.yaml
   #  -> put the API key in .env as GOPHISH_API_KEY
   phish-aware deploy-check               # confirms connectivity
   ```

5. Get an approver to sign off `authorization.yaml` (`authorized: true`), then:

   ```bash
   phish-aware validate assets/campaigns/sample_campaign.yaml
   phish-aware run      assets/campaigns/sample_campaign.yaml
   # ...after recipients interact:
   phish-aware fetch <campaign_id>
   ```

## Tear down

```bash
docker compose down          # keep data
docker compose down -v       # also delete the GoPhish database volume
```

## Notes

- The phishing server on `:8080` is where landing pages are served and tracking pixels
  resolve. Your campaign `url` should point at a host that maps to this server.
- GoPhish's admin cert is self-signed, so `phish-aware` defaults to `verify_tls: false`.
