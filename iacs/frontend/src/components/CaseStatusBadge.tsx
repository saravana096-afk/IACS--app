import { Tag } from "antd";

const STAGE_COLORS: Record<string, string> = {
  DRAFT: "default",
  FIRST_APPROVAL: "blue",
  INTERMEDIATE_APPROVAL: "cyan",
  ENTITY_HEAD_APPROVAL: "geekblue",
  ADEO_TRIAGE: "purple",
  SECTION_HEAD_REVIEW: "volcano",
  SECTION_ANALYST_ANALYSIS: "orange",
  DEPT_ANALYST_REVIEW: "gold",
  DEPT_HEAD_APPROVAL: "lime",
  SECTOR_HEAD_FINAL: "green",
  RESOLVED: "success",
  REJECTED: "error",
};

export default function CaseStatusBadge({ stage }: { stage: string }) {
  return <Tag color={STAGE_COLORS[stage] ?? "default"}>{stage.replace(/_/g, " ")}</Tag>;
}
