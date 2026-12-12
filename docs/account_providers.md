# Google sign-in and account recovery setup

These features are disabled until their service settings are configured. The existing username/password sign-in remains available. Never commit API keys or put them in frontend files.

## Google sign-in

1. In Google Cloud, configure the OAuth consent screen and create an OAuth client of type **Web application**. Add the exact website origin to its authorized JavaScript origins (for example, `https://lc-gate.vercel.app`). Add `http://localhost:8765` and/or `http://127.0.0.1:8765` if testing locally. Google's [setup guide](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid) describes this process. While the consent screen is in testing mode, add the Google accounts that will test it.
2. Set `GOOGLE_CLIENT_ID` to the web client ID in the backend's environment. A client secret is not needed for this identity-token flow.
3. Apply the database migration from the `backend` directory with `python -m alembic upgrade head`, then restart the backend. Render's configured start command applies migrations during deployment. The Google button appears on the sign-in page when the client ID is configured.

Google identities are identified by Google's verified subject ID. A Google account is not automatically linked to a username account, even if their email addresses match. Google-only users sign in and recover access through Google.

## Password recovery

1. Create a [Resend](https://resend.com/) account and configure a verified sending domain. Create an API key in Resend. Resend's testing sender can have delivery restrictions; a verified domain is needed for general delivery.
2. Set these backend environment variables:

   ```dotenv
   RESEND_API_KEY=your_resend_api_key
   EMAIL_FROM=LC-track <noreply@your-verified-domain.example>
   PUBLIC_APP_URL=https://lc-gate.vercel.app
   ```

   `PUBLIC_APP_URL` must be the HTTPS website origin with no path or trailing slash. For local testing only, `http://127.0.0.1:8765` or `http://localhost:8765` is allowed. The Resend HTTPS API works with Render's free tier, which blocks standard outbound SMTP ports.
3. Restart or redeploy the backend after setting the variables and applying migrations. Once email is configured, new username accounts must enter a recovery email during registration and open the verification link. Existing users can sign in and select **Set recovery email** on the public page; the address is not changed until the verification link is opened.
4. The **Forgot password?** link sends a single-use, 30-minute reset link to a verified recovery address. Completing the reset signs out existing sessions. Users who never verified a recovery email cannot use this self-service flow. Admin credentials are set separately in Render and are not covered by the reset form.

For local testing with a configured database, run `.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v` from the project root. These tests mock Google and email delivery; actual provider sign-in and delivery require configured accounts.
