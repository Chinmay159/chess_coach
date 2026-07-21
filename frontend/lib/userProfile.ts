import type { User } from "@supabase/supabase-js";

export function stringMetadataValue(value: unknown): string | null {
  return typeof value === "string" && value.trim().length > 0 ? value : null;
}

export function displayNameForUser(user: User | null): string {
  return (
    stringMetadataValue(user?.user_metadata?.full_name) ??
    stringMetadataValue(user?.user_metadata?.name) ??
    user?.email?.split("@")[0] ??
    "Player"
  );
}

export function googleAvatarUrlForUser(user: User | null): string | null {
  const googleIdentity = user?.identities?.find((identity) => identity.provider === "google");
  if (!googleIdentity) {
    return null;
  }

  const identityData = googleIdentity.identity_data;
  return (
    stringMetadataValue(identityData?.avatar_url) ??
    stringMetadataValue(identityData?.picture) ??
    null
  );
}
