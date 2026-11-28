package com.horsecoder.agentlab.whereprior;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.horsecoder.common.whuTalent.core.AppStarter;
import com.horsecoder.common.whuTalent.core.integration.where.WherePriorGateway;
import com.horsecoder.common.whuTalent.core.service.where.WherePriorService;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import javax.sql.DataSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.datasource.AbstractDataSource;
import org.springframework.test.context.testng.AbstractTestNGSpringContextTests;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.RestTemplate;
import org.testng.Assert;
import org.testng.annotations.BeforeClass;
import org.testng.annotations.Test;

/** Real AppStarter, HTTP/Feign controllers, transactions, FlowScan and registered events.
 * Only database connections and the external model provider are test doubles. */
@SpringBootTest(classes = {AppStarter.class, WhereScaffoldIntegrationTest.Infrastructure.class},
    webEnvironment = SpringBootTest.WebEnvironment.DEFINED_PORT,
    properties = {"server.port=31845", "spring.profiles.active=dev", "eureka.client.enabled=false",
        "spring.cache.type=none", "logging.level.com.horsecoder.common.whuTalent=WARN"})
public class WhereScaffoldIntegrationTest extends AbstractTestNGSpringContextTests {
    private static final String PREFIX = "@com.horsecoder.common.whuTalent.dataTesting.core/";
    private static final ObjectMapper JSON = new ObjectMapper();
    private final RestTemplate http = testHttp();
    private final StubProvider stub = new StubProvider();
    private final Map<String, String> configuration = new HashMap<>();
    private final Map<String, Object> snapshots = new LinkedHashMap<>();
    @Autowired private WherePriorGateway gateway;
    @Autowired private WherePriorService priorService;

    private static RestTemplate testHttp() {
        org.springframework.http.client.SimpleClientHttpRequestFactory factory = new org.springframework.http.client.SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(3000); factory.setReadTimeout(15000);
        return new RestTemplate(factory);
    }

    @BeforeClass(alwaysRun = true)
    public void configureProvider() {
        WherePriorController provider = (WherePriorController) ReflectionTestUtils.getField(gateway, "provider");
        configuration.put("WHERE_PRIOR_ALLOW_LLM", "true");
        configuration.put("WHERE_PRIOR_BASE_URL", "http://127.0.0.1:9/v1");
        configuration.put("WHERE_PRIOR_API_KEY", "test-only-never-sent");
        configuration.put("WHERE_PRIOR_MODEL", "deterministic-engineering-stub");
        ReflectionTestUtils.setField(provider, "configuration", (java.util.function.Function<String,String>) configuration::get);
        ReflectionTestUtils.setField(provider, "http", stub);
    }

    @Test
    public void officialScaffoldAndFrozenWhereContracts() throws Exception {
        // Every generic skill and the scaffold composition remain callable through both entrances.
        assertGeneric("ADD", "{\"num1\":-8,\"num2\":3}", -5.0);
        assertGeneric("SUBTRACT", "{\"num1\":8,\"num2\":3}", 5.0);
        assertGeneric("MULTIPLY", "{\"num1\":8,\"num2\":3}", 24.0);
        assertGeneric("DIVIDE", "{\"num1\":8,\"num2\":2}", 4.0);
        assertGeneric("MAX", "{\"num1\":8,\"num2\":3}", 8.0);
        assertGeneric("ABS", "{\"num\":-8}", 8.0);
        assertGeneric("CONCAT", "{\"text1\":\"a\",\"text2\":\"b\"}", "ab");
        assertGeneric("TRIM", "{\"text\":\" a \"}", "a");
        assertGeneric("UPPERCASE", "{\"text\":\"abc\"}", "ABC");
        assertGeneric("LENGTH", "{\"text\":\"abc\"}", 3);
        assertGeneric("IS_BLANK", "{\"text\":\"  \"}", true);
        assertGeneric("ADD_ABS", "{\"num1\":-8,\"num2\":3}", 5.0);

        ObjectNode empty = view();
        int before = stub.payloads.size();
        JsonNode needsTask = JSON.readTree(run(PREFIX + "FLOW_RUN", object("structure", empty.toString())).path("result").asText());
        Assert.assertEquals(needsTask.path("status").asText(), "INPUT_REQUIRED");
        Assert.assertEquals(stub.payloads.size(), before);

        ObjectNode generic = taskView("@cn.edu.whu/FLOW_ADD_ABS", (ObjectNode) JSON.readTree("{\"num1\":-8,\"num2\":3}"));
        Assert.assertEquals(run(PREFIX + "FLOW_RUN", object("structure", generic.toString())).path("result").asText(), "5.0");
        expectRejected(taskView(PREFIX + "FLOW_RUN", JSON.createObjectNode()));
        expectRejected(JSON.createObjectNode());
        expectRejected(taskView("@missing/FLOW", JSON.createObjectNode()));
        // A failed invocation must not contaminate the servlet thread's next engine context.
        assertGeneric("CONCAT", "{\"text1\":\"after\",\"text2\":\" failure\"}", "after failure");

        comparePaths("strict", request("Which population is greater than 100?"), "SUCCEEDED", "[[1,1,100]]");
        comparePaths("two", request("Which population is greater than 100 and country is Canada?"), "SUCCEEDED", "[[1,1,100],[2,0,\"Canada\"]]");
        comparePaths("zero", request("List all cities"), "SUCCEEDED", "[]");
        comparePaths("inclusive", request("Which population is at least 100?"), "SUCCEEDED", null);
        comparePaths("or", request("Which country is Canada or USA?"), "CLARIFY", null);
        comparePaths("grounding", request("Which country is Canada?"), "SUCCEEDED", "[[2,0,\"Canada\"]]");
        Assert.assertTrue(JSON.valueToTree(snapshots.get("grounding")).toString().contains("groundingReview"), "Exercise the actual conditional grounding review event");
        ObjectNode headerOnly = request("Which population is greater than 100?");
        ((ObjectNode) headerOnly.path("table")).remove("headers");
        JsonNode adapted = JSON.readTree(run(PREFIX + "FLOW_RUN", object("structure", taskView(PREFIX + "WIKISQL_WHERE_GENERATION", object("request", headerOnly.toString())).toString())).path("result").asText());
        Assert.assertEquals(adapted.path("status").asText(), "SUCCEEDED");
        snapshots.put("canonicalHeaderAdapter", adapted);
        ((ObjectNode) headerOnly.path("table")).putArray("headers").add("conflict");
        expectRejected(taskView(PREFIX + "WIKISQL_WHERE_GENERATION", object("request", headerOnly.toString())));

        // Actual current prior graph travels through structure without changing its meaning.
        String fixture = System.getProperty("where.knowledge.fixture");
        ObjectNode graph;
        if (fixture == null) {
            try (java.io.InputStream stream = getClass().getResourceAsStream("/where/knowledge-view.json")) {
                Assert.assertNotNull(stream, "Current frozen knowledge fixture must be packaged with tests");
                graph = (ObjectNode) JSON.readTree(stream);
            }
        } else graph = (ObjectNode) JSON.readTree(Files.readAllBytes(Paths.get(fixture)));
        ObjectNode graphRequest = request("Which population is greater than 100?");
        graphRequest.remove("knowledgeContext");
        ObjectNode graphParams = JSON.createObjectNode(); graphParams.set("request", graphRequest);
        graph.set("execution", execution(PREFIX + "WIKISQL_WHERE_GENERATION", graphParams));
        JsonNode graphResult = JSON.readTree(run(PREFIX + "FLOW_RUN", object("structure", graph.toString())).path("result").asText());
        Assert.assertEquals(graphResult.path("status").asText(), "SUCCEEDED");
        snapshots.put("currentKnowledge", graphResult);

        ObjectNode priorRequest = request("Which population is greater than 100?");
        priorRequest.set("knowledge", priorRequest.remove("knowledgeContext"));
        JsonNode prepared = JSON.valueToTree(priorService.prepare(priorRequest).getBody());
        Assert.assertEquals(prepared.path("status").asText(), "READY"); snapshots.put("prepare", prepared);
        ObjectNode parsed = JSON.valueToTree(priorService.parse(priorRequest).getBody());
        Assert.assertEquals(parsed.path("status").asText(), "SUCCEEDED");
        parsed.remove("latencyMs"); snapshots.put("parse", parsed);
        JsonNode parsedViaRun = JSON.readTree(run(PREFIX + "FLOW_RUN", object("structure",
                taskView(PREFIX + "WHERE_PRIOR_PARSE", object("request", priorRequest.toString())).toString())).path("result").asText());
        ((ObjectNode) parsedViaRun).remove("latencyMs");
        Assert.assertEquals(parsedViaRun, parsed, "E1 must use the same frozen provider through FLOW_RUN");

        // Disabled, malformed and failed providers retain the frozen error envelope and stage.
        configuration.put("WHERE_PRIOR_ALLOW_LLM", "false");
        comparePaths("disabled", request("Which population is greater than 100?"), "FLOW_ERROR", null);
        configuration.put("WHERE_PRIOR_ALLOW_LLM", "true");
        stub.invalid = true;
        comparePaths("malformed", request("Which population is greater than 100?"), "FLOW_ERROR", null);
        stub.invalid = false;
        stub.fail = true;
        comparePaths("providerFailure", request("Which population is greater than 100?"), "FLOW_ERROR", null);
        stub.fail = false;
        comparePaths("afterFailure", request("Which population is greater than 100?"), "SUCCEEDED", "[[1,1,100]]");

        ObjectNode invalid = request("");
        comparePaths("invalidQuestion", invalid, "INVALID_REQUEST", null);
        JsonNode health = http.getForObject("http://127.0.0.1:31845/api/where-prior/health", JsonNode.class);
        Assert.assertEquals(health.path("status").asText(), "READY");
        Assert.assertTrue(Infrastructure.transactions.get() > 25, "Official transactional controllers must be exercised");
        snapshots.put("providerPayloads", stub.payloads);
        String output = System.getProperty("where.snapshot.output");
        if (output != null) Files.write(Paths.get(output), JSON.writerWithDefaultPrettyPrinter().writeValueAsBytes(snapshots));
    }

    private void assertGeneric(String name, String params, Object expected) throws Exception {
        JsonNode input = JSON.readTree(params);
        JsonNode result = run("@cn.edu.whu/FLOW_" + name, input);
        Assert.assertEquals(result.path("result"), JSON.valueToTree(expected), name);
        JsonNode facade = post("/facade/engine/flow", envelope("@cn.edu.whu/FLOW_" + name, input)).getBody();
        Assert.assertEquals(facade, result, "Feign facade must return a raw result map");
    }

    private void comparePaths(String name, ObjectNode request, String status, String expectedConds) throws Exception {
        JsonNode direct = JSON.readTree(run(PREFIX + "WIKISQL_WHERE_GENERATION", object("request", request.toString())).path("result").asText());
        // Same request through the scaffold's standard structure entrance.
        JsonNode throughRun = JSON.readTree(run(PREFIX + "FLOW_RUN", object("structure",
            taskView(PREFIX + "WIKISQL_WHERE_GENERATION", object("request", request.toString())).toString())).path("result").asText());
        Assert.assertEquals(throughRun, direct, name + ": dispatch must preserve all stage results and model metadata");
        Assert.assertEquals(direct.path("status").asText(), status, name + ": " + direct);
        if (expectedConds != null) Assert.assertEquals(direct.path("conds"), JSON.readTree(expectedConds), name);
        snapshots.put(name, direct);
    }

    private JsonNode run(String flowId, JsonNode params) {
        ResponseEntity<JsonNode> response = post("/api/engine/flow", envelope(flowId, params));
        Assert.assertEquals(response.getStatusCodeValue(), 200, response.toString());
        JsonNode body = response.getBody();
        Assert.assertTrue(body.path("data").has("value"), body.toString());
        return body.path("data").path("value");
    }

    private void expectRejected(ObjectNode structure) {
        try {
            ResponseEntity<JsonNode> response = post("/api/engine/flow", envelope(PREFIX + "FLOW_RUN", object("structure", structure.toString())));
            Assert.assertTrue(response.getStatusCodeValue() >= 400 || !response.getBody().path("data").has("value"), response.toString());
        } catch (HttpStatusCodeException expected) { Assert.assertTrue(expected.getRawStatusCode() >= 400); }
    }

    private ResponseEntity<JsonNode> post(String route, JsonNode body) {
        HttpHeaders headers = new HttpHeaders(); headers.setContentType(MediaType.APPLICATION_JSON);
        return http.postForEntity("http://127.0.0.1:31845" + route, new HttpEntity<>(body, headers), JsonNode.class);
    }
    private static ObjectNode envelope(String id, JsonNode params) {
        ObjectNode result = JSON.createObjectNode(); result.put("flowId", id); result.set("params", params); return result;
    }
    private static ObjectNode object(String key, String value) { ObjectNode node = JSON.createObjectNode(); node.put(key, value); return node; }
    private static ObjectNode view() { ObjectNode node = JSON.createObjectNode(); node.put("id", "engineering-test"); node.putArray("elements"); node.putArray("links"); return node; }
    private static ObjectNode execution(String id, ObjectNode params) { return envelope(id, params); }
    private static ObjectNode taskView(String id, ObjectNode params) { ObjectNode node = view(); node.set("execution", execution(id, params)); return node; }
    private static ObjectNode request(String question) throws IOException {
        ObjectNode node = JSON.createObjectNode(); node.put("question", question);
        node.set("table", JSON.readTree("{\"id\":\"engineering-cities\",\"header\":[\"City\",\"Population\",\"Country\"],\"headers\":[\"City\",\"Population\",\"Country\"],\"types\":[\"text\",\"real\",\"text\"],\"rows\":[[\"Toronto\",120,\"Canada\"],[\"Vancouver\",90,\"Canada\"],[\"Seattle\",110,\"USA\"]]}"));
        node.set("knowledgeContext", JSON.readTree("{\"version\":\"wikisql-where-prior-v1\",\"activeTableId\":\"engineering-cities\",\"atoms\":[],\"patterns\":[],\"relations\":[]}"));
        return node;
    }

    private static final class StubProvider extends RestTemplate {
        final List<JsonNode> payloads = new ArrayList<>();
        boolean invalid, fail;
        @Override public synchronized <T> T postForObject(String url, Object request, Class<T> responseType, Object... variables) {
            try {
                if (fail) throw new IllegalStateException("deterministic provider outage");
                JsonNode payload = JSON.valueToTree(((HttpEntity<?>) request).getBody());
                payloads.add(payload.deepCopy());
                JsonNode prefix = JSON.readTree(payload.path("messages").path(1).path("content").asText());
                if (payload.path("messages").size() == 2) {
                    ObjectNode answer = JSON.createObjectNode(); answer.put("status", "SUCCEEDED");
                    answer.set("conds", JSON.readTree("[[1,1,100]]")); answer.put("explanation", "deterministic compatibility fixture");
                    return responseType.cast(remote(answer.toString()));
                }
                String dynamicText = payload.path("messages").path(2).path("content").asText();
                // Frozen extraction prompts serialize a missing conditions node as an empty value.
                // Parse that fixture locally; the recorded provider payload remains byte-for-byte intact.
                JsonNode dynamic = JSON.readTree(dynamicText.substring(dynamicText.indexOf('\n') + 1)
                    .replaceAll("\"conditions\":(?=[,}])", "\"conditions\":null"));
                String task = dynamic.path("task").asText();
                String question = prefix.path("question").asText();
                ObjectNode answer = JSON.createObjectNode();
                if (task.equals("WHERE_CONDITION_EXTRACT")) {
                    ArrayNode conditions = answer.putArray("conditions");
                    if (question.contains("100")) conditions.addObject().put("surface", "100").put("value", 100);
                    if (question.contains("Canada")) conditions.addObject().put("surface", "Canada").put("value", "Canada");
                    if (question.contains("USA")) conditions.addObject().put("surface", "USA").put("value", "USA");
                } else if (task.equals("WHERE_CONDITION_REVIEW")) answer.putArray("missing");
                else if (task.equals("WHERE_GROUNDING_REVIEW")) answer.put("column", 2).put("reason", "explicit country field");
                else {
                    String field = task.equals("WHERE_COLUMN_MATCH") ? "columns" : task.equals("WHERE_OPERATOR_RECOGNIZE") ? "operators" : "values";
                    ArrayNode output = answer.putArray(field);
                    for (JsonNode condition : dynamic.path("conditions")) {
                        boolean number = condition.path("surface").asText().equals("100");
                        if (field.equals("columns")) {
                            if (question.equals("Which country is Canada?")) output.addNull();
                            else output.add(number ? 1 : 2);
                        }
                        else if (field.equals("operators")) output.add(number ? (question.contains("at least") ? ">=" : ">") : "=");
                        else output.add(condition.path("value").deepCopy());
                    }
                }
                return responseType.cast(remote(invalid ? "not JSON" : answer.toString()));
            } catch (Exception error) { throw new IllegalStateException(error); }
        }

        private static ObjectNode remote(String content) {
            ObjectNode remote = JSON.createObjectNode(); remote.put("model", "deterministic-engineering-stub");
            remote.putArray("choices").addObject().put("finish_reason", "stop").putObject("message").put("content", content);
            remote.putObject("usage").put("total_tokens", 1); return remote;
        }
    }

    @TestConfiguration
    public static class Infrastructure {
        static final AtomicInteger transactions = new AtomicInteger();
        @Bean public FrozenBaselineHttpTransport frozenBaselineHttpTransport(WherePriorService service) {
            return new FrozenBaselineHttpTransport(service);
        }
        @Bean public DataSource dataSource() {
            return new AbstractDataSource() {
                @Override public Connection getConnection() throws SQLException {
                    Connection connection = org.mockito.Mockito.mock(Connection.class);
                    DatabaseMetaData metadata = org.mockito.Mockito.mock(DatabaseMetaData.class);
                    org.mockito.Mockito.when(metadata.getDatabaseProductName()).thenReturn("MySQL");
                    org.mockito.Mockito.when(connection.getMetaData()).thenReturn(metadata);
                    org.mockito.Mockito.when(connection.getAutoCommit()).thenReturn(true);
                    org.mockito.Mockito.doAnswer(call -> { transactions.incrementAndGet(); return null; }).when(connection).commit();
                    return connection;
                }
                @Override public Connection getConnection(String username, String password) throws SQLException { return getConnection(); }
            };
        }
    }

    /** Original frozen classes need HTTP for differential verification only; absent from production. */
    @org.springframework.web.bind.annotation.RestController
    public static class FrozenBaselineHttpTransport {
        private final WherePriorService service;
        public FrozenBaselineHttpTransport(WherePriorService service) { this.service = service; }
        @org.springframework.web.bind.annotation.PostMapping("/api/where-prior/skill")
        public ResponseEntity<Map<String, Object>> skill(@org.springframework.web.bind.annotation.RequestBody JsonNode input) {
            return service.skillResponse(input);
        }
    }
}
