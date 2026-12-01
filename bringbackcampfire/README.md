# Bring back Crampfire

Requested domain: **bringbackcampfire.com** (without the r in Crampfire). This package is the website and the signup backend, not a domain registration or a deployed service.

## Preview
Open `index.html` in any browser. This is a standalone design preview; it never stores submissions locally. To try real signup locally, install Python 3.10 or newer, open a terminal in this folder and run `python app.py`. Visit `http://localhost:8000`. To enable the organizer page locally, set `ADMIN_PASSWORD` to a strong secret of at least 16 characters before starting the app. The organizer login is username `organizer` and that password. For Mac/Linux, for example: `ADMIN_PASSWORD='replace-with-a-long-random-secret' python3 app.py`. Local test records are stored in `data/` and should not be uploaded or committed.

## Publish the actual website
This is a Python WSGI app with SQLite. Any host that supports a persistent disk, HTTPS, and outbound HTTPS requests will work. A Render blueprint is included as one example (a paid web service and persistent disk are needed for durable storage). Alternatively configure the web service manually with the settings in `render.yaml`.

1. Register the requested domain through a registrar if it is available, or use a domain you already control.
2. Create a private Git repository with the contents of this folder (not the ZIP itself). Do not commit credentials or the `data` folder.
3. Create a Render Blueprint from that repository. Review current pricing and approve any paid services. The service uses a persistent disk; do not remove it or deploy to an ephemeral filesystem.
4. Set `RESEND_API_KEY` and `DIGEST_FROM` if you want one-click email delivery. You can leave these unset with manual service configuration and use CSV export instead. See next section.
5. In the host's custom domain settings, add `bringbackcampfire.com`. Follow the host's DNS instructions at your domain registrar. Optionally add `www.bringbackcampfire.com` and redirect it to the primary domain. Wait for the provider to issue HTTPS before sharing the site.
6. Test signup on the live site, open `/admin` over HTTPS, export a test signup, test email delivery and remove the test address.

## Organizer: collect and email addresses
Visit `https://bringbackcampfire.com/admin` after deployment. Username: `organizer`. Password: the secret `ADMIN_PASSWORD` value in your host settings (the blueprint generates one). Keep it private. The organizer page shows the number of unique addresses; addresses themselves are never displayed publicly. You can export all addresses with signup timestamps to a CSV, remove an address on request, or send the entire CSV to your own inbox in one email. Duplicate signups are ignored, without revealing whether an address was already registered.

For one-click delivery, create a Resend account, verify a sending domain that you own, generate an API key, set `RESEND_API_KEY` and set `DIGEST_FROM` to an authorized sender such as `Crampfire <signup@your-verified-domain.example>` (replace with your actual verified domain). `DIGEST_TO` defaults to `sarakkohler@gmail.com`. Do not put the API key in the website source. A successful request means Resend accepted the message; actual inbox delivery depends on the provider. This sends **one email to the organizer**, with all signups in a CSV attachment. It does not send mass mail to signups. Use BCC or a consent-based mailing tool if you contact participants, and honor unsubscribe requests.

## Operational notes
- Keep HTTPS enabled. Protect your organizer password and rotate it if exposed. Back up the private signup list regularly. Delete it when no longer needed.
- A hidden anti-bot field, basic server-side validation and duplicate detection are included; add host-level rate limits or CAPTCHA if spam becomes an issue. No third-party analytics or trackers are included. Signups are self-reported, not email-verified.
- The signup widget and the separate commitment-email step are intentionally distinct to preserve the supplied instructions. The mail link prefills the commitment statement.
- The site uses a self-contained SVG starfield and system fonts. No external image dependencies.
- Campaign copy is supplied by the organizer; this package does not verify its claims or include the 103 videos. Confirm redistribution rights and applicable platform rules before sharing videos.
