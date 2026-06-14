import { Alert, Button, Card, Col, Descriptions, Row, Typography, message } from "antd";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams } from "react-router-dom";
import { casesApi } from "../../api/cases";
import { tasksApi } from "../../api/tasks";
import CaseHistory from "../../components/CaseHistory";
import CaseStatusBadge from "../../components/CaseStatusBadge";
import TaskActionPanel from "../../components/TaskActionPanel";
import { useAuth } from "../../auth/AuthProvider";
import { useState, useEffect } from "react";

export default function CaseDetail() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();
  const qc = useQueryClient();
  const navigate = useNavigate();

  const { data: caseData, isLoading } = useQuery({
    queryKey: ["case", id],
    queryFn: () => casesApi.get(Number(id)),
  });

  const { data: worklist = [] } = useQuery({
    queryKey: ["worklist"],
    queryFn: tasksApi.worklist,
  });

  // Find the active task for this case that the current user has claimed
  const activeTask = worklist.find((t) => t.case_id === Number(id));

  if (isLoading) return <Typography.Text>Loading...</Typography.Text>;
  if (!caseData) return <Alert type="error" message="Case not found" />;

  const onActionSuccess = () => {
    qc.invalidateQueries({ queryKey: ["case", id] });
    qc.invalidateQueries({ queryKey: ["worklist"] });
    qc.invalidateQueries({ queryKey: ["workbasket"] });
    message.success("Action completed");
  };

  return (
    <Row gutter={16}>
      <Col span={16}>
        <Card
          title={
            <span>
              {caseData.reference_no} &nbsp;
              <CaseStatusBadge stage={caseData.current_stage} />
            </span>
          }
          extra={<Button onClick={() => navigate(-1)}>Back</Button>}
        >
          <Descriptions column={1} bordered size="small">
            <Descriptions.Item label="Request Name">{caseData.request_name}</Descriptions.Item>
            <Descriptions.Item label="Description">{caseData.description}</Descriptions.Item>
            <Descriptions.Item label="Stage"><CaseStatusBadge stage={caseData.current_stage} /></Descriptions.Item>
          </Descriptions>

          {activeTask && (
            <div style={{ marginTop: 16 }}>
              <Typography.Text strong>Your active task: </Typography.Text>
              <Typography.Text type="secondary">{activeTask.task_name}</Typography.Text>
              <div style={{ marginTop: 8 }}>
                <TaskActionPanel
                  taskId={activeTask.task_id}
                  currentStage={caseData.current_stage}
                  onSuccess={onActionSuccess}
                />
              </div>
            </div>
          )}
        </Card>
      </Col>
      <Col span={8}>
        <Card title="History">
          <CaseHistory history={caseData.history ?? []} />
        </Card>
      </Col>
    </Row>
  );
}
