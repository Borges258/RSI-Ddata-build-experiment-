package com.horsecoder.common.whuTalent.core.flow.execution;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.util.List;
import java.util.Map;
import org.springframework.stereotype.Service;

/** Knowledge is data. An explicit task selects an already registered capability. */
@Service
public class FlowStructureRunner {
    public static final String FLOW_ID = "@com.horsecoder.common.whuTalent.dataTesting.core/FLOW_RUN";
    private final ObjectMapper json = new ObjectMapper();
    private final FlowInvocation invocation;
    private final List<FlowTaskAdapter> adapters;
    public FlowStructureRunner(FlowInvocation invocation, List<FlowTaskAdapter> adapters) {
        this.invocation = invocation; this.adapters = adapters;
    }

    public String run(String structure) throws Exception {
        JsonNode view = json.readTree(structure);
        if (view == null || !view.isObject() || !view.path("elements").isArray() || !view.path("links").isArray())
            throw new IllegalArgumentException("structure must contain canvas elements and links");
        if (!view.has("execution")) {
            ObjectNode result = json.createObjectNode();
            result.put("status", "INPUT_REQUIRED");
            result.put("message", "The canvas supplies knowledge; an execution task is required to run a capability");
            result.putArray("required").add("execution.flowId").add("execution.params");
            return result.toString();
        }
        JsonNode task = view.path("execution");
        String flowId = task.path("flowId").asText("");
        if (!task.isObject() || flowId.trim().isEmpty() || !task.path("params").isObject())
            throw new IllegalArgumentException("execution requires flowId and params");
        if (FLOW_ID.equals(flowId)) throw new IllegalArgumentException("FLOW_RUN cannot dispatch itself");
        Map<String, Object> params = json.convertValue(task.path("params"), new TypeReference<Map<String, Object>>() {});
        for (FlowTaskAdapter adapter : adapters) if (adapter.supports(flowId)) {
            params = adapter.adapt(view, params); break;
        }
        Map<String, Object> results = invocation.invoke(flowId, params);
        Object result = results.size() == 1 && results.containsKey("result") ? results.get("result") : results;
        return result instanceof String ? (String) result : json.writeValueAsString(result);
    }
}
