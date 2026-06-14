import { Timeline, Typography } from "antd";
import dayjs from "dayjs";
import type { CaseHistoryOut } from "../api/cases";

const { Text } = Typography;

export default function CaseHistory({ history }: { history: CaseHistoryOut[] }) {
  return (
    <Timeline
      items={history.map((h) => ({
        children: (
          <div>
            <Text strong>{h.action.toUpperCase()}</Text>
            {h.stage_from && (
              <Text type="secondary"> · {h.stage_from} → {h.stage_to}</Text>
            )}
            <br />
            <Text type="secondary">{h.actor_name} · {dayjs(h.timestamp).format("DD MMM YYYY HH:mm")}</Text>
            {h.comment && <><br /><Text italic>"{h.comment}"</Text></>}
          </div>
        ),
      }))}
    />
  );
}
