export function readTextStream(
  response: Response,
  onChunk: (chunk: string) => void,
): Promise<void>;
