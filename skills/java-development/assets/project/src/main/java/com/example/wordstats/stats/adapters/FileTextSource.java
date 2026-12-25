package com.example.wordstats.stats.adapters;

import com.example.wordstats.stats.TextSource;
import com.example.wordstats.stats.TextUnavailableException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

/** Reads UTF-8 text files; translates I/O failures into the feature's error. */
public final class FileTextSource implements TextSource {
  /** Creates a source that reads files relative to the working directory. */
  public FileTextSource() {}

  @Override
  public String read(String location) throws TextUnavailableException {
    try {
      return Files.readString(Path.of(location), StandardCharsets.UTF_8);
    } catch (IOException | InvalidPathException e) {
      throw new TextUnavailableException(location, e);
    }
  }
}
