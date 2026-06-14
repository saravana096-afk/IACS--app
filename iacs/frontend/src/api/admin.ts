import client from "./client";

export const adminApi = {
  // Users
  listUsers: () => client.get("/admin/users").then((r) => r.data),
  createUser: (body: object) => client.post("/admin/users", body).then((r) => r.data),
  updateUser: (id: number, body: object) => client.put(`/admin/users/${id}`, body).then((r) => r.data),
  deleteUser: (id: number) => client.delete(`/admin/users/${id}`),

  // Entities
  listEntities: () => client.get("/admin/entities").then((r) => r.data),
  createEntity: (body: object) => client.post("/admin/entities", body).then((r) => r.data),
  updateEntity: (id: number, body: object) => client.put(`/admin/entities/${id}`, body).then((r) => r.data),

  // Entity relations
  listEntityRelations: () => client.get("/admin/entity-relations").then((r) => r.data),
  createEntityRelation: (body: object) => client.post("/admin/entity-relations", body).then((r) => r.data),
  updateEntityRelation: (id: number, body: object) => client.put(`/admin/entity-relations/${id}`, body).then((r) => r.data),
  deleteEntityRelation: (id: number) => client.delete(`/admin/entity-relations/${id}`),

  // Org structure
  listSectors: () => client.get("/admin/sectors").then((r) => r.data),
  createSector: (body: object) => client.post("/admin/sectors", body).then((r) => r.data),
  listDepartments: () => client.get("/admin/departments").then((r) => r.data),
  createDepartment: (body: object) => client.post("/admin/departments", body).then((r) => r.data),
  listSections: () => client.get("/admin/sections").then((r) => r.data),
  createSection: (body: object) => client.post("/admin/sections", body).then((r) => r.data),
};
