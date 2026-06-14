import client from "./client";

export interface TaskOut {
  task_id: string;
  task_name: string;
  task_key: string;
  process_instance_id: string;
  case_id: number;
  reference_no: string;
  request_name: string;
  entity_id: number;
  current_stage: string;
  created_time?: string;
  assignee?: string;
}

export interface TaskActionRequest {
  action: string;
  target_stage?: string;
  target_section_id?: number;
  comment?: string;
}

export const tasksApi = {
  workbasket: () => client.get<TaskOut[]>("/tasks/workbasket").then((r) => r.data),
  worklist: () => client.get<TaskOut[]>("/tasks/worklist").then((r) => r.data),
  claim: (taskId: string) => client.post(`/tasks/${taskId}/claim`),
  release: (taskId: string) => client.post(`/tasks/${taskId}/release`),
  action: (taskId: string, body: TaskActionRequest) =>
    client.post(`/tasks/${taskId}/action`, body),
};
