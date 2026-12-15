import charmap.data.DatasetLoader;
import charmap.evaluation.Evaluator;
import charmap.hashing.HashUtils;

import java.nio.file.Files;
import java.nio.file.Path;

/** Reuse the same shuffled keys and query frequencies across the complete grid. */
public final class Replay {
    public static void main(String[] args) throws Exception {
        Path raw = Path.of(args[1]);
        if (!HashUtils.VERSION.equals(args[3])) {
            throw new IllegalStateException("Unexpected hash version");
        }
        var data = DatasetLoader.load(Path.of(args[0]), Long.parseLong(args[2]));
        for (String line : Files.readAllLines(raw.resolve("grid.tsv"))) {
            String[] fields = line.split("\t");
            int p = Integer.parseInt(fields[0]);
            int bytes = Integer.parseInt(fields[1]);
            System.err.printf("Evaluating P=%d, budget=%d B%n", p, bytes);
            Path output = raw.resolve("p" + p + "_b" + bytes);
            new Evaluator(data, p, bytes, output, "position").run(raw.resolve(fields[2]));
        }
    }
}
