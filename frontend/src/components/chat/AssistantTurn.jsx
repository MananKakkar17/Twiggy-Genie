import { Link } from "react-router-dom";
import { visibleBlocks } from "../../lib/chatReducer.js";
import { seconds } from "../../lib/money.js";
import Icon from "../Icon.jsx";
import { LogoMark } from "../Logo.jsx";
import DishCluster from "./DishCluster.jsx";
import Markdown from "./Markdown.jsx";
import OrderBlock from "./OrderBlock.jsx";
import PreviewBlock from "./PreviewBlock.jsx";
import ToolTrace from "./ToolTrace.jsx";
import TrackingTurn from "./TrackingTurn.jsx";

function groupBlocks(blocks) {
  const groups = [];
  for (const block of blocks) {
    const last = groups[groups.length - 1];
    if (block.kind === "tool" && last && last.kind === "tools") last.tools.push(block);
    else if (block.kind === "tool") groups.push({ kind: "tools", tools: [block] });
    else groups.push(block);
  }
  return groups;
}

function Footer({ turn }) {
  if (!turn.usage) return null;
  const { llm_calls: llm, tool_calls: tools, latency_ms: ms, cost_usd: cost, models } = turn.usage;
  const model = (models || [])[0]?.split("/").pop();
  return (
    <p className="turn-meta mono">
      {llm} model {llm === 1 ? "call" : "calls"}, {tools} tool {tools === 1 ? "call" : "calls"}, {seconds(ms)}
      {cost ? `, $${cost.toFixed(4)}` : ""}
      {model ? `, ${model}` : ""}
      {turn.runId ? (
        <>
          {" "}
          <Link to={`/app/runs?run=${turn.runId}`} className="link-subtle">
            View run
          </Link>
        </>
      ) : null}
    </p>
  );
}

export default function AssistantTurn({ turn, status }) {
  if (turn.kind === "tracking") return <TrackingTurn turn={turn} />;
  const groups = groupBlocks(visibleBlocks(turn));
  const waiting = turn.streaming && groups.length === 0;
  return (
    <div className="msg msg-assistant">
      <span className="avatar" aria-hidden="true">
        <LogoMark size={20} />
      </span>
      <div className="msg-body">
        {groups.map((group, i) => {
          switch (group.kind) {
            case "tools":
              return <ToolTrace key={i} tools={group.tools} />;
            case "text":
              return (
                <div key={i} className="bubble">
                  <Markdown text={group.text} />
                </div>
              );
            case "dishes":
              return <DishCluster key={i} block={group} />;
            case "preview":
              return <PreviewBlock key={i} block={group} />;
            case "ack":
              return (
                <div key={i} className="notice notice-warn" role="note">
                  <Icon name="alert" size={18} />
                  <div>
                    <b>One more yes needed</b>
                    {group.messages.map((m) => (
                      <p key={m}>{m}</p>
                    ))}
                  </div>
                </div>
              );
            case "order":
              return <OrderBlock key={i} block={group} />;
            case "gate":
              return (
                <div key={i} className="notice notice-danger" role="note">
                  <Icon name="shield" size={18} />
                  <div>
                    <b>Blocked by a safety rule</b>
                    <p>{group.message}</p>
                  </div>
                </div>
              );
            case "error":
              return (
                <div key={i} className="notice notice-danger" role="alert">
                  <Icon name="alert" size={18} />
                  <p>{group.message}</p>
                </div>
              );
            default:
              return null;
          }
        })}
        {waiting ? (
          <div className="bubble bubble-wait" role="status">
            <span className="typing" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <span className="sr-only">Genie is thinking</span>
          </div>
        ) : null}
        {turn.streaming && status ? (
          <p className="status-line" role="status">
            <span className="spinner" aria-hidden="true" />
            {status}
          </p>
        ) : null}
        {!turn.streaming ? <Footer turn={turn} /> : null}
      </div>
    </div>
  );
}
