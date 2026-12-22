import { Badge } from "@/components/ui/badge";
import { isApiAvailable } from "@/lib/api/health";

export async function ApiStatus() {
  const available = await isApiAvailable();

  return available ? (
    <Badge>Available</Badge>
  ) : (
    <Badge variant="destructive">Unavailable</Badge>
  );
}
