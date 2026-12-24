/** @file Value objects returned by the statistics use case. */

/** Line and word counts for one text input. */
export interface TextStats {
  readonly source: string;
  readonly lines: number;
  readonly words: number;
}
