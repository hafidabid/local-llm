import { PrismLight as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import bash from "react-syntax-highlighter/dist/esm/languages/prism/bash";
import json from "react-syntax-highlighter/dist/esm/languages/prism/json";
import jsx from "react-syntax-highlighter/dist/esm/languages/prism/jsx";
import tsx from "react-syntax-highlighter/dist/esm/languages/prism/tsx";
import typescript from "react-syntax-highlighter/dist/esm/languages/prism/typescript";
import javascript from "react-syntax-highlighter/dist/esm/languages/prism/javascript";
import python from "react-syntax-highlighter/dist/esm/languages/prism/python";
import markup from "react-syntax-highlighter/dist/esm/languages/prism/markup";
import css from "react-syntax-highlighter/dist/esm/languages/prism/css";
import sql from "react-syntax-highlighter/dist/esm/languages/prism/sql";
import yaml from "react-syntax-highlighter/dist/esm/languages/prism/yaml";
import markdown from "react-syntax-highlighter/dist/esm/languages/prism/markdown";
import rust from "react-syntax-highlighter/dist/esm/languages/prism/rust";
import go from "react-syntax-highlighter/dist/esm/languages/prism/go";

const langs: Record<string, unknown> = {
  bash,
  sh: bash,
  shell: bash,
  json,
  jsx,
  tsx,
  typescript,
  ts: typescript,
  javascript,
  js: javascript,
  python,
  py: python,
  markup,
  html: markup,
  xml: markup,
  css,
  sql,
  yaml,
  yml: yaml,
  markdown,
  md: markdown,
  rust,
  go,
};

for (const [name, def] of Object.entries(langs)) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  SyntaxHighlighter.registerLanguage(name, def as any);
}

export default function Highlighter({
  language,
  value,
}: {
  language: string;
  value: string;
}) {
  const supported = language in langs ? language : "text";
  return (
    <SyntaxHighlighter
      language={supported}
      style={oneDark}
      customStyle={{
        margin: 0,
        background: "transparent",
        fontSize: "0.8rem",
        padding: "0.75rem",
      }}
    >
      {value}
    </SyntaxHighlighter>
  );
}
