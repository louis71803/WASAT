import { PDFDocument } from "pdf-lib";

export interface PreparedUploadItem {
  file: File;
  batchGroupId?: string;
  chunkIndex?: number;
  chunkTotal?: number;
  pageRange?: string;
}

const MAX_SINGLE_PDF_BYTES = 15 * 1024 * 1024;
const MAX_SINGLE_PDF_PAGES = 20;
const MAX_CHUNK_BYTES = 12 * 1024 * 1024;
const DEFAULT_PAGES_PER_CHUNK = 10;
const FALLBACK_PAGES_PER_CHUNK = 5;
const MAX_BATCH_CHUNKS = 10;
const MAX_SPLIT_PAGES = 100;

function makeBatchGroupId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `pdf-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

function isPdfFile(file: File): boolean {
  return file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
}

async function buildPdfSlice(
  srcDoc: PDFDocument,
  startIdx: number,
  endIdxExclusive: number
): Promise<Uint8Array> {
  const partDoc = await PDFDocument.create();
  const indices: number[] = [];
  for (let i = startIdx; i < endIdxExclusive; i += 1) {
    indices.push(i);
  }
  const copied = await partDoc.copyPages(srcDoc, indices);
  for (const page of copied) {
    partDoc.addPage(page);
  }
  return partDoc.save();
}

async function splitLargePdf(
  file: File,
  onProgress?: (msg: string) => void
): Promise<PreparedUploadItem[]> {
  const bytes = await file.arrayBuffer();
  const srcDoc = await PDFDocument.load(bytes, { ignoreEncryption: true });
  const totalPages = srcDoc.getPageCount();

  if (file.size <= MAX_SINGLE_PDF_BYTES && totalPages <= MAX_SINGLE_PDF_PAGES) {
    return [{ file }];
  }

  if (totalPages > MAX_SPLIT_PAGES) {
    throw new Error(
      `「${file.name}」共 ${totalPages} 頁，超過單輪拆批上限（最多 100 頁 / 10 批），請先擷取重點章節後再上傳。`
    );
  }

  const estChunks = Math.ceil(totalPages / DEFAULT_PAGES_PER_CHUNK);
  onProgress?.(`正在自動拆解大型 PDF（${totalPages} 頁 → 約 ${estChunks} 批）…`);

  const rawSlices: Array<{ bytes: Uint8Array; startPage: number; endPage: number }> = [];
  for (let start = 0; start < totalPages; start += DEFAULT_PAGES_PER_CHUNK) {
    const end = Math.min(totalPages, start + DEFAULT_PAGES_PER_CHUNK);
    const sliceBytes = await buildPdfSlice(srcDoc, start, end);
    if (sliceBytes.byteLength > MAX_CHUNK_BYTES && end - start > FALLBACK_PAGES_PER_CHUNK) {
      for (let sub = start; sub < end; sub += FALLBACK_PAGES_PER_CHUNK) {
        const subEnd = Math.min(end, sub + FALLBACK_PAGES_PER_CHUNK);
        const subBytes = await buildPdfSlice(srcDoc, sub, subEnd);
        rawSlices.push({ bytes: subBytes, startPage: sub + 1, endPage: subEnd });
      }
    } else {
      rawSlices.push({ bytes: sliceBytes, startPage: start + 1, endPage: end });
    }
  }

  if (rawSlices.length > MAX_BATCH_CHUNKS) {
    throw new Error(
      `「${file.name}」拆解後為 ${rawSlices.length} 批，超過單輪上限（${MAX_BATCH_CHUNKS} 批），請分次上傳。`
    );
  }

  const batchGroupId = makeBatchGroupId();
  const baseName = file.name.replace(/\.pdf$/i, "");
  const total = rawSlices.length;

  return rawSlices.map((slice, idx) => {
    const range = `${slice.startPage}-${slice.endPage}`;
    const partBytes = new Uint8Array(slice.bytes.byteLength);
    partBytes.set(slice.bytes);
    const partFile = new File([partBytes.buffer], `${baseName}_p${range}.pdf`, {
      type: "application/pdf",
    });
    return {
      file: partFile,
      batchGroupId,
      chunkIndex: idx + 1,
      chunkTotal: total,
      pageRange: range,
    };
  });
}

export async function prepareFilesForUpload(
  files: File[],
  onProgress?: (msg: string) => void
): Promise<PreparedUploadItem[]> {
  const prepared: PreparedUploadItem[] = [];
  for (const file of files) {
    if (isPdfFile(file)) {
      const items = await splitLargePdf(file, onProgress);
      prepared.push(...items);
    } else {
      prepared.push({ file });
    }
  }
  return prepared;
}
