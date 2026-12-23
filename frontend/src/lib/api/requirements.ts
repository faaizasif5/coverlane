import "server-only";

import { callApi } from "./client";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Requirements = Schemas["RequirementsResponse"];

export function getRequirements() {
  return callApi("Loading the requirements", (client) =>
    client.GET("/requirements"),
  );
}

export function changeRequirements(change: Schemas["RequirementsChange"]) {
  return callApi("Changing the requirements", (client) =>
    client.PUT("/requirements", { body: change }),
  );
}
