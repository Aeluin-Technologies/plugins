package com.galadril.qualification;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Objects;

/** Check the Java-facing Kotlin bindings against the operator-reviewed byte inventory. */
public final class WireTest {
    private WireTest() {}

    /** Fail on a missing contract, changed digest or absent JVM resources. */
    public static void main(String[] args) throws IOException, NoSuchAlgorithmException {
        try (var stream = Objects.requireNonNull(WireTest.class.getResourceAsStream("/sdk/SHA256SUMS"))) {
            var pins = new String(stream.readAllBytes(), StandardCharsets.US_ASCII).lines().toList();
            var sha256 = MessageDigest.getInstance("SHA-256");
            for (Contract contract : Contract.values()) {
                var digest = HexFormat.of().formatHex(sha256.digest(contract.bytes()));
                if (!pins.contains(digest + "  " + contract.getPath())) {
                    throw new AssertionError("Unexpected contract bytes for " + contract);
                }
            }
        }
    }
}
