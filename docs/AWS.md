# Deploying on AWS (simplest route)

1. Launch an EC2 instance (Ubuntu, t3.medium), allow inbound 22 from your IP and 3000.
2. Install Docker and the compose plugin, clone the repo, copy `.env.example` to `.env`, set real passwords.
3. `docker compose up -d --build`, then open `http://<public-ip>:3000`.

Set every password and `SECRET_KEY` in `.env` to long random values. Plain HTTP exposes passwords: add HTTPS
(a reverse proxy such as Caddy with a domain) and set `COOKIE_SECURE=1` in the backend environment before sharing a public link.
