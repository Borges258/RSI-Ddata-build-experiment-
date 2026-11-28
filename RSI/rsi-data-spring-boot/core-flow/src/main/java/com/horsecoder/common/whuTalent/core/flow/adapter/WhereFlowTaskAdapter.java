package com.horsecoder.common.whuTalent.core.flow.adapter;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.horsecoder.common.whuTalent.core.flow.Skill.Where.WhereRequestMerge;
import com.horsecoder.common.whuTalent.core.flow.execution.FlowTaskAdapter;
import java.util.Collections;
import java.util.Map;
import org.springframework.stereotype.Component;

/** Wire adaptation only. Direct historical flow requests retain their original behavior. */
@Component
public class WhereFlowTaskAdapter implements FlowTaskAdapter {
    private final ObjectMapper json = new ObjectMapper();
    @Override public boolean supports(String flowId) { return WhereRequestMerge.FLOW_ID.equals(flowId); }

    @Override public Map<String, Object> adapt(JsonNode view, Map<String, Object> params) throws Exception {
        Object raw = params.get("request");
        JsonNode parsed = raw instanceof String ? json.readTree((String) raw) : json.valueToTree(raw);
        if (parsed == null || !parsed.isObject()) throw new IllegalArgumentException("execution.params.request must be a JSON object or its serialized form");
        ObjectNode request = ((ObjectNode) parsed).deepCopy();
        JsonNode table = request.path("table");
        if (table.isObject()) {
            ObjectNode object = (ObjectNode) table;
            if (object.has("header") && object.has("headers") && !object.path("header").equals(object.path("headers")))
                throw new IllegalArgumentException("table.header and table.headers must agree");
            if (!object.has("headers") && object.path("header").isArray()) object.set("headers", object.path("header").deepCopy());
            if (!object.has("header") && object.path("headers").isArray()) object.set("header", object.path("headers").deepCopy());
        }
        // Explicit knowledge/ablation contexts are authoritative; do not inject a different graph.
        if (!request.has("structure") && !request.has("knowledge") && !request.has("knowledgeContext")) {
            ObjectNode knowledgeView = ((ObjectNode) view).deepCopy();
            knowledgeView.remove("execution");
            request.put("structure", knowledgeView.toString());
        }
        return Collections.<String, Object>singletonMap("request", request.toString());
    }
}
