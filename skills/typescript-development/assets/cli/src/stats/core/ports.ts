/** @file Ports the core needs from the outside world. */

/** Supplies the text content of a named input. */
export interface TextSource {
  /** Return the full text of the input, or throw an InputError. */
  read(name: string): Promise<string>;
}
