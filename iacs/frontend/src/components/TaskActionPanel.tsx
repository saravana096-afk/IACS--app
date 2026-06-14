import { Button, Form, Input, Modal, Select, Space } from "antd";
import { useState } from "react";
import { referenceApi } from "../api/reference";
import { tasksApi } from "../api/tasks";
import { useAuth } from "../auth/AuthProvider";
import { useQuery } from "@tanstack/react-query";

const ENTITY_STAGES = ["DRAFT", "FIRST_APPROVAL", "INTERMEDIATE_APPROVAL", "ENTITY_HEAD_APPROVAL"];

interface Props {
  taskId: string;
  currentStage: string;
  onSuccess: () => void;
}

export default function TaskActionPanel({ taskId, currentStage, onSuccess }: Props) {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const [selectedAction, setSelectedAction] = useState("");
  const [loading, setLoading] = useState(false);
  const [form] = Form.useForm();

  const { data: sections } = useQuery({
    queryKey: ["sections"],
    queryFn: referenceApi.sections,
    enabled: user?.role === "department_head",
  });

  if (!user) return null;

  const actions: { label: string; value: string }[] = [];

  if (["first_approver", "intermediate_approver", "entity_head"].includes(user.role)) {
    actions.push({ label: "Approve", value: "approve" });
    actions.push({ label: "Return", value: "return" });
    if (user.role === "entity_head") {
      actions.push({ label: "Reject", value: "reject" });
    }
  }
  if (user.role === "department_head" && currentStage === "ADEO_TRIAGE") {
    actions.push({ label: "Assign to Section", value: "assign_to_section" });
    actions.push({ label: "Assign to Dept Analyst", value: "assign_to_analyst" });
    actions.push({ label: "Return to Entity Head", value: "return" });
  }
  if (user.role === "section_head") {
    actions.push({ label: "Send to Section Analyst", value: "send_to_analyst" });
    actions.push({ label: "Approve (send to Dept Analyst)", value: "approve" });
  }
  if (user.role === "section_analyst") {
    actions.push({ label: "Complete Analysis", value: "approve_analysis" });
  }
  if (user.role === "department_analyst") {
    actions.push({ label: "Approve", value: "approve" });
  }
  if (user.role === "department_head" && currentStage === "DEPT_HEAD_APPROVAL") {
    actions.push({ label: "Send to Sector Head", value: "approve" });
  }
  if (user.role === "sector_head") {
    actions.push({ label: "Final Approve", value: "approve" });
  }

  if (actions.length === 0) return null;

  const submit = async (values: Record<string, unknown>) => {
    setLoading(true);
    try {
      await tasksApi.action(taskId, {
        action: selectedAction,
        target_stage: values.target_stage as string | undefined,
        target_section_id: values.target_section_id as number | undefined,
        comment: values.comment as string | undefined,
      });
      setOpen(false);
      form.resetFields();
      onSuccess();
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <Space wrap>
        {actions.map((a) => (
          <Button
            key={a.value}
            type={a.value === "reject" ? "default" : "primary"}
            danger={a.value === "reject"}
            onClick={() => { setSelectedAction(a.value); setOpen(true); }}
          >
            {a.label}
          </Button>
        ))}
      </Space>

      <Modal
        open={open}
        title={actions.find((a) => a.value === selectedAction)?.label}
        onCancel={() => setOpen(false)}
        onOk={() => form.submit()}
        confirmLoading={loading}
      >
        <Form form={form} layout="vertical" onFinish={submit}>
          {selectedAction === "return" && (
            <Form.Item name="target_stage" label="Return to stage" rules={[{ required: true }]}>
              <Select options={ENTITY_STAGES.map((s) => ({ label: s.replace(/_/g, " "), value: s }))} />
            </Form.Item>
          )}
          {selectedAction === "assign_to_section" && (
            <Form.Item name="target_section_id" label="Section" rules={[{ required: true }]}>
              <Select
                options={(sections ?? []).map((s: { id: number; name: string }) => ({ label: s.name, value: s.id }))}
              />
            </Form.Item>
          )}
          <Form.Item name="comment" label="Comment (optional)">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </>
  );
}
