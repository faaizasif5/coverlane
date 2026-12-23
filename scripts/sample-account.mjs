// The account for local development. Its password is public, so it must never exist anywhere else.
export const SAMPLE_ACCOUNT = {
  // Belongs to the organization in supabase/sample.sql.
  id: "5a3e1c0e-0000-4000-8000-000000000002",
  email: "sam@example.com",
  password: "sample-password",
};

/** Creates the sample account if it does not exist yet. */
export async function createSampleAccount(supabaseUrl, secretKey) {
  if (!["127.0.0.1", "localhost"].includes(new URL(supabaseUrl).hostname)) {
    throw new Error("The sample account may only be created on this computer.");
  }
  const response = await fetch(`${supabaseUrl}/auth/v1/admin/users`, {
    method: "POST",
    headers: { apikey: secretKey, "Content-Type": "application/json" },
    body: JSON.stringify({ ...SAMPLE_ACCOUNT, email_confirm: true }),
  });
  if (response.ok) return;
  const { error_code: code } = await response.json().catch(() => ({}));
  if (code !== "email_exists") {
    throw new Error(`Could not create the sample account (${response.status} ${code ?? ""}).`);
  }
}
