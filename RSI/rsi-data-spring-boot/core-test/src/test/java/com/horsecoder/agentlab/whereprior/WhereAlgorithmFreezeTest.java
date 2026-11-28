package com.horsecoder.agentlab.whereprior;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import org.testng.Assert;
import org.testng.annotations.Test;

/** Enforces the formal experiment's frozen source/prompt/prior boundary in normal Maven tests. */
public class WhereAlgorithmFreezeTest {
    @Test public void formalAlgorithmHashesMustRemainFrozen() throws Exception {
        Path backend = Paths.get(System.getProperty("user.dir")).toAbsolutePath();
        while (backend != null && !Files.isDirectory(backend.resolve("core-flow"))) backend = backend.getParent();
        Assert.assertNotNull(backend, "Run this test inside the scaffold checkout");
        JsonNode manifest = new ObjectMapper().readTree(Files.readAllBytes(backend.resolve("algorithm-freeze/where-v1.json")));
        for (JsonNode entry : manifest.path("files")) {
            Path source = backend.resolve(entry.path("path").asText()).normalize();
            if (entry.path("path").asText().startsWith("../")) {
                String relative = entry.path("path").asText();
                while (relative.startsWith("../")) relative = relative.substring(3);
                source = backend.resolve("algorithm-freeze/fixtures").resolve(relative).normalize();
            }
            Assert.assertTrue(Files.isRegularFile(source), "Frozen file missing: " + source);
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(source));
            StringBuilder actual = new StringBuilder();
            for (byte value : digest) actual.append(String.format("%02x", value & 255));
            Assert.assertEquals(actual.toString(), entry.path("integratedSha256").asText(), "Frozen algorithm changed: " + source);
        }
    }
}
