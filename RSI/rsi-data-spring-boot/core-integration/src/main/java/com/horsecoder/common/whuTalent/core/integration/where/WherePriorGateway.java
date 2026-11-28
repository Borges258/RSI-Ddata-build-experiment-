package com.horsecoder.common.whuTalent.core.integration.where;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.horsecoder.agentlab.whereprior.WherePriorController;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;

/** Owns the frozen provider adapter inside the scaffold's integration/runtime lifecycle. */
@Service
public class WherePriorGateway {
    private final WherePriorController provider;
    private final ObjectMapper json = new ObjectMapper();

    // The frozen class is used as an implementation library, never scanned as a web controller.
    public WherePriorGateway() { this.provider = new WherePriorController(); }

    public Map<String, Object> health() { return provider.health(); }
    public ResponseEntity<Map<String, Object>> prepare(JsonNode input) { return provider.prepare(input); }
    public ResponseEntity<Map<String, Object>> parse(JsonNode input) { return provider.parse(input); }
    public ResponseEntity<Map<String, Object>> skillResponse(JsonNode input) { return provider.skill(input); }

    public ObjectNode skill(ObjectNode input) {
        try {
            // Retain JSON transport normalization, including number representations.
            ResponseEntity<Map<String, Object>> response = provider.skill(json.readTree(input.toString()));
            JsonNode body = json.readTree(json.writeValueAsBytes(response.getBody()));
            if (response.getStatusCodeValue() != 200)
                throw new IllegalStateException("WHERE model service HTTP " + response.getStatusCodeValue()
                        + ": " + body.path("errorCode").asText("UNKNOWN"));
            if (!body.isObject()) throw new IllegalStateException("WHERE model service returned invalid JSON");
            return (ObjectNode) body;
        } catch (Exception error) {
            throw new IllegalStateException("WHERE model request failed: " + error.getMessage(), error);
        }
    }
}
