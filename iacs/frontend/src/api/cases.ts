import client from "./client";

export interface CaseOut {
  id: number;
  reference_no: string;
  request_name: string;
  description: string;
  entity_id: number;
  current_stage: string;
  target_department_id?: number;
  target_section_id?: number;
  created_by: number;
  created_at: string;
  updated_at: string;
}

export interface CaseHistoryOut {
  id: number;
  stage_from?: string;
  stage_to: string;
  action: string;
  performed_by: number;
  actor_name?: string;
  comment?: string;
  timestamp: string;
}

export interface CaseDetailOut extends CaseOut {
  history: CaseHistoryOut[];
}

export const casesApi = {
  list: () => client.get<CaseOut[]>("/cases").then((r) => r.data),
  get: (id: number) => client.get<CaseDetailOut>(`/cases/${id}`).then((r) => r.data),
  create: (body: { request_name: string; description: string }) =>
    client.post<CaseOut>("/cases", body).then((r) => r.data),
};
