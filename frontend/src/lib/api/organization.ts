import "server-only";

import { cache } from "react";

import { callApi } from "./client";
import type { components } from "./schema";
import { DELETE_TIMEOUT_MS } from "./vendors";

export type Organization = components["schemas"]["CurrentOrganizationResponse"];

/** Returns the signed-in user's organization. Asks the API once per page view. */
export const getOrganization = cache(() =>
  callApi("Loading the organization", (client) => client.GET("/organization")),
);

/** Creates a demo workspace for a guest. */
export function createDemo() {
  return callApi("Opening the demo", (client) => client.POST("/demo"));
}

export function createOrganization(name: string) {
  return callApi("Creating an organization", (client) =>
    client.POST("/organization", { body: { name } }),
  );
}

export function renameOrganization(name: string) {
  return callApi("Renaming the organization", (client) =>
    client.PUT("/organization", { body: { name } }),
  );
}

/** Deletes everything that the user has, with their account, for good. */
export function deleteOrganization() {
  return callApi(
    "Deleting the organization",
    (client) => client.DELETE("/organization"),
    DELETE_TIMEOUT_MS,
  );
}
