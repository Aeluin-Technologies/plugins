package com.galadril.qualification

/** Reviewed resources available to JVM extension authors on the classpath. */
public enum class Contract(public val path: String) {
    MANIFEST("sdk/manifest-v1.schema.json"),
    AUTHORIZATION("sdk/avro/authz.avsc"),
    OBSERVATION("sdk/avro/observation_context.avsc"),
    ;

    /**
     * Read a fresh copy without mutable shared state or network resolution.
     *
     * @throws IllegalStateException if the reviewed contract is absent.
     * @throws java.io.IOException if the packaged stream cannot be read.
     */
    public fun bytes(): ByteArray =
        checkNotNull(Contract::class.java.getResourceAsStream("/$path")) {
            "Missing bundled contract: $path"
        }.use { it.readBytes() }
}
