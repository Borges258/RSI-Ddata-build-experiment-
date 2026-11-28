package audit;

import cc.eamon.open.flow.core.FlowEngine;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.horsecoder.common.whuTalent.core.flow.Run.code.FlowCodeRun;
import com.horsecoder.common.whuTalent.core.flow.Skill.Where.WhereConditionExtract;
import com.horsecoder.common.whuTalent.core.flow.Skill.Where.WhereRequestMerge;
import com.horsecoder.agentlab.whereprior.WherePriorController;
import org.springframework.http.ResponseEntity;
import java.util.Map;

/** Offline observations only. No Spring server, environment import or network request. */
public final class ContractProbe {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static void observation(String name, Object value) {
        System.out.println("OBSERVATION " + name + " = " + value);
    }
    public static void main(String[] args) throws Exception {
        new FlowCodeRun().flowCodeRun("{\"id\":\"generic\",\"elements\":[],\"links\":[]}");
        observation("generic_FLOW_CODE_RUN_result", FlowEngine.instance().retrieve("result"));
        FlowEngine.instance().release();

        ObjectNode request = (ObjectNode) JSON.readTree("{\"question\":\"population greater than 100\","
                + "\"table\":{\"id\":\"t\",\"header\":[\"Population\"],\"types\":[\"real\"],\"rows\":[[110]]},"
                + "\"knowledgeContext\":{\"version\":\"wikisql-where-prior-v1\",\"activeTableId\":\"t\","
                + "\"atoms\":[],\"patterns\":[],\"relations\":[]}}");
        new WhereRequestMerge().prepare(request.toString());
        ObjectNode prepared = (ObjectNode) JSON.readTree((String) FlowEngine.instance().retrieve(WhereRequestMerge.FLOW_ID, "request"));
        observation("header_only_request_passes_composition_prepare", !((Boolean) FlowEngine.instance().retrieve(WhereRequestMerge.FLOW_ID, "halt")));
        ObjectNode skillRequest = JSON.createObjectNode();
        skillRequest.put("task", "WHERE_CONDITION_EXTRACT");
        skillRequest.set("request", prepared);
        ResponseEntity<Map<String,Object>> response = new WherePriorController().skill(skillRequest);
        observation("same_request_rejected_by_external_skill_HTTP", response.getStatusCodeValue());
        observation("external_skill_error", response.getBody());
        FlowEngine.instance().release();

        request.remove("knowledgeContext");
        try {
            new WhereConditionExtract().run(request.toString());
            throw new AssertionError("Expected immediate missing-knowledgeContext rejection");
        } catch (IllegalArgumentException expected) {
            observation("standalone_child_hidden_precondition", expected.getMessage());
        }

        ObjectNode structure = JSON.createObjectNode();
        structure.putArray("elements");
        structure.putArray("links");
        request.put("structure", structure.toString());
        new WhereRequestMerge().prepare(request.toString());
        observation("composition_prepare_initial_context", FlowEngine.instance().retrieve(WhereRequestMerge.FLOW_ID, "request"));
        FlowEngine.instance().release();

        request.remove("structure");
        request.set("table", JSON.readTree("{\"id\":\"t\",\"header\":[\"Left\",\"Right\"],\"types\":[\"text\",\"text\"],\"rows\":[[\"A\",\"B\"]]}"));
        request.with("table").putArray("valueAliases")
                .addObject().put("column", 0).put("alias", "local").put("canonical", "A");
        request.with("table").withArray("valueAliases")
                .addObject().put("column", 1).put("alias", "local").put("canonical", "B");
        new WhereRequestMerge().prepare(request.toString());
        ObjectNode flattened = (ObjectNode) JSON.readTree((String) FlowEngine.instance().retrieve(WhereRequestMerge.FLOW_ID, "request"));
        observation("column_scoped_aliases_after_prepare", flattened.path("table").path("valueAliases"));
        FlowEngine.instance().release();
    }
}
