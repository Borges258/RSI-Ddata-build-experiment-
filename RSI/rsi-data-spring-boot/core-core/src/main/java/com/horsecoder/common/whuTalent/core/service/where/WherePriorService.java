package com.horsecoder.common.whuTalent.core.service.where;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.horsecoder.common.whuTalent.core.integration.where.WherePriorGateway;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;

/** Business boundary shared by registered flows and historical experiment HTTP consumers. */
@Service
public class WherePriorService {
    private final WherePriorGateway gateway;
    public WherePriorService(WherePriorGateway gateway) { this.gateway = gateway; }
    public ObjectNode skill(ObjectNode input) { return gateway.skill(input); }
    public Map<String, Object> health() { return gateway.health(); }
    public ResponseEntity<Map<String, Object>> prepare(JsonNode input) { return gateway.prepare(input); }
    public ResponseEntity<Map<String, Object>> parse(JsonNode input) { return gateway.parse(input); }
    public ResponseEntity<Map<String, Object>> skillResponse(JsonNode input) { return gateway.skillResponse(input); }
}
