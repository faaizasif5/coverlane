import "server-only";

import { cache } from "react";

import { callApi } from "./client";

/** Returns the signed-in user's organization. Asks the API once per page view. */
export const getOrganization = cache(() =>
  callApi("Loading the organization", (client) => client.GET("/organization")),
);
