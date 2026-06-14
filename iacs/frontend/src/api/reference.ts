import client from "./client";

export const referenceApi = {
  entities: () => client.get("/reference/entities").then((r) => r.data),
  sectors: () => client.get("/reference/sectors").then((r) => r.data),
  departments: () => client.get("/reference/departments").then((r) => r.data),
  sections: () => client.get("/reference/sections").then((r) => r.data),
};
