export interface Components {
  readonly scheme: string;
  readonly hostname: string | null;
  readonly username: string;
  readonly password: string;
  readonly port: string;
  readonly pathname: string;
  readonly query: string | null;
  readonly fragment: string | null;
  readonly opaque: boolean;
}
export interface ErrorInfo {
  code: string;
  source: "input" | "base";
  position: number;
  state: string;
}
export type ParseResult =
  | {
      ok: true;
      href: string;
      origin: string;
      record: Components;
      searchParams: string;
      trace: string[];
    }
  | { ok: false; error: ErrorInfo; trace: string[] };
export function parse(value: string, base?: string | null): ParseResult;
export function validate(value: string, base?: string | null): boolean;
export function domainToASCII(input: string): string;
export class URLParseError extends TypeError implements ErrorInfo {
  constructor(result: Extract<ParseResult, { ok: false }>);
  code: string;
  source: "input" | "base";
  position: number;
  state: string;
  trace: string[];
}
export interface URL extends Components {}
export class URL {
  constructor(value: string, base?: string | null);
  readonly href: string;
  readonly origin: string;
  readonly searchParams: string;
  resolve(reference: string): URL;
  toString(): string;
  toJSON(): string;
}
