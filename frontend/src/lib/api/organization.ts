import "server-only";

import { cache } from "react";

import { callApi } from "./client";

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
