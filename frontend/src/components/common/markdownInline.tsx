import React, { useState } from "react";

export interface InlineMarkdownOptions {
  imageBasePath?: string;
}

export function resolveMarkdownImageSrc(
  rawSrc: string,
  imageBasePath?: string
): string {
  const trimmed = rawSrc.trim();
  if (
    imageBasePath &&
    (trimmed.startsWith("../images/") || trimmed.startsWith("./images/"))
  ) {
    const filename = trimmed.replace(/^\.\.?\/images\//, "");
    const base = imageBasePath.endsWith("/")
      ? imageBasePath
      : `${imageBasePath}/`;
    return `${base}${filename}`;
  }
  return trimmed;
}

export const MarkdownImage: React.FC<{ src: string; alt: string }> = ({
  src,
  alt,
}) => {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <span className="my-2 block px-3 py-2 rounded-xl border border-dashed border-[#DFD4C4] dark:border-[#3A342E] bg-[var(--wasat-surface-muted)]/60 text-[11px] text-[var(--wasat-text-muted)]">
        {alt || "示意圖片暫時無法載入"}
      </span>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      onError={() => setFailed(true)}
      className="my-3 max-w-full rounded-xl border border-[#E5DDD0] dark:border-[#342F2A] shadow-sm block"
    />
  );
};

// Matches inline code, markdown images, bold (allowing nested code), italic, and safe http(s) links.
const INLINE_TOKEN_SOURCE =
  "(`[^`]+`|!\\[[^\\]]*\\]\\([^)]+\\)|\\*\\*[\\s\\S]+?\\*\\*|\\[[^\\]]+\\]\\(https?:\\/\\/[^)]+\\)|\\*[^*\\n]+?\\*)";

const MAX_INLINE_DEPTH = 6;

export function renderInlineMarkdown(
  text: string,
  options?: InlineMarkdownOptions,
  keyPrefix = "in",
  depth = 0
): React.ReactNode[] {
  const cleaned = text.replace(/<br\s*\/?>/gi, " / ");
  if (depth >= MAX_INLINE_DEPTH) {
    return [<React.Fragment key={`${keyPrefix}-d`}>{cleaned}</React.Fragment>];
  }

  const tokenRe = new RegExp(INLINE_TOKEN_SOURCE, "g");
  const result: React.ReactNode[] = [];
  let lastIndex = 0;
  let tokenIdx = 0;

  let match: RegExpExecArray | null = tokenRe.exec(cleaned);

  while (match !== null) {
    if (match.index > lastIndex) {
      result.push(
        <React.Fragment key={`${keyPrefix}-t-${tokenIdx++}`}>
          {cleaned.slice(lastIndex, match.index)}
        </React.Fragment>
      );
    }

    const token = match[0];
    const tokenKey = `${keyPrefix}-${tokenIdx++}`;

    if (token.startsWith("`") && token.endsWith("`") && token.length > 2) {
      result.push(
        <code
          key={tokenKey}
          className="px-1 py-0.5 rounded bg-black/10 dark:bg-white/10 font-mono text-[11px] break-words [overflow-wrap:anywhere]"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("![")) {
      const imgMatch = /^!\[([^\]]*)\]\(([^)]+)\)$/.exec(token);
      if (imgMatch) {
        const resolvedSrc = resolveMarkdownImageSrc(
          imgMatch[2],
          options?.imageBasePath
        );
        result.push(
          <MarkdownImage key={tokenKey} src={resolvedSrc} alt={imgMatch[1]} />
        );
      } else {
        result.push(<React.Fragment key={tokenKey}>{token}</React.Fragment>);
      }
    } else if (token.startsWith("**") && token.endsWith("**") && token.length > 4) {
      result.push(
        <strong key={tokenKey} className="font-bold">
          {renderInlineMarkdown(token.slice(2, -2), options, `${tokenKey}-b`, depth + 1)}
        </strong>
      );
    } else if (token.startsWith("[")) {
      const linkMatch = /^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/.exec(token);
      if (linkMatch) {
        result.push(
          <a
            key={tokenKey}
            href={linkMatch[2]}
            target="_blank"
            rel="noopener noreferrer"
            className="text-[#D97757] dark:text-[#E88D6D] underline hover:opacity-80 break-all [overflow-wrap:anywhere]"
          >
            {renderInlineMarkdown(linkMatch[1], options, `${tokenKey}-a`, depth + 1)}
          </a>
        );
      } else {
        result.push(<React.Fragment key={tokenKey}>{token}</React.Fragment>);
      }
    } else if (token.startsWith("*") && token.endsWith("*") && token.length > 2) {
      result.push(
        <em key={tokenKey} className="italic">
          {renderInlineMarkdown(token.slice(1, -1), options, `${tokenKey}-i`, depth + 1)}
        </em>
      );
    } else {
      result.push(<React.Fragment key={tokenKey}>{token}</React.Fragment>);
    }

    lastIndex = match.index + token.length;
    if (tokenRe.lastIndex <= match.index) {
      tokenRe.lastIndex = match.index + 1;
    }
    match = tokenRe.exec(cleaned);
  }

  if (lastIndex < cleaned.length) {
    result.push(
      <React.Fragment key={`${keyPrefix}-tail`}>
        {cleaned.slice(lastIndex)}
      </React.Fragment>
    );
  }

  return result;
}
