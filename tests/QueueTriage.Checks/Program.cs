using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using QueueTriage;

const string snapshotName = "get_queue_snapshot";
const string policyName = "read_triage_policy";
const string policy = "An empty queue with a fresh sample can be monitored.";
var sample = new QueueSnapshot(0, 0, 0, 0, 5);
var completed = 0;

var requests = await Check("Read both tools and return a decision",
    [Assistant("", Tool(snapshotName), Tool(policyName)), Assistant("monitor")],
    Triage.Monitor, "ok", [snapshotName, policyName]);
var initial = requests[0];
Require(!initial.TryGetProperty("think", out _), "The default must preserve the model's thinking mode.");
var advertisedTools = initial.GetProperty("tools").EnumerateArray()
    .Select(t => t.GetProperty("function").GetProperty("name").GetString()).ToArray();
Require(advertisedTools.SequenceEqual([snapshotName, policyName]), "Unexpected tool schema.");
var replies = requests[1].GetProperty("messages").EnumerateArray()
    .Where(m => m.GetProperty("role").GetString() == "tool").ToArray();
Require(replies.Length == 2, "Both tool responses must be sent to the model.");
Require(replies[0].GetProperty("tool_name").GetString() == snapshotName, "Wrong snapshot tool name.");
var snapshotJson = replies[0].GetProperty("content").GetString()!;
Require(JsonSerializer.Deserialize<QueueSnapshot>(snapshotJson, JsonSerializerOptions.Web) == sample, "Wrong snapshot.");
using var snapshotBody = JsonDocument.Parse(snapshotJson);
Require(snapshotBody.RootElement.EnumerateObject().Count() == 5, "Only the five measurements may reach the model.");
Require(replies[1].GetProperty("content").GetString() == policy, "Wrong policy text.");

var direct = await Check("Disable thinking on every request when selected",
    [Assistant("", Tool(snapshotName), Tool(policyName)), Assistant("monitor")],
    Triage.Monitor, "ok", [snapshotName, policyName], disableThinking: true);
Require(direct.All(r => r.GetProperty("think").ValueKind == JsonValueKind.False), "Expected think=false throughout the case.");

await Check("Reject a decision without tool evidence", [Assistant("monitor")],
    Triage.Review, "missing_evidence", []);
await Check("Reject a tool outside the read-only allowlist", [Assistant("", Tool("purge_queue"))],
    Triage.Review, "tool_denied", []);
await Check("Reject a request for a different queue", [Assistant("", Tool(snapshotName, new { queue = "other" }))],
    Triage.Review, "invalid_arguments", []);
await Check("Reject an unrecognized decision",
    [Assistant("", Tool(snapshotName), Tool(policyName)), Assistant("restart")],
    Triage.Review, "invalid_action", [snapshotName, policyName]);
await Check("Bound repeated model requests",
    [Assistant("", Tool(snapshotName)), Assistant("", Tool(snapshotName)), Assistant("", Tool(snapshotName)), Assistant("", Tool(snapshotName))],
    Triage.Review, "request_limit", [snapshotName, snapshotName, snapshotName, snapshotName]);
await Check("Bound the number of tool calls in a batch",
    [Assistant("", Tool(snapshotName), Tool(snapshotName), Tool(snapshotName), Tool(snapshotName), Tool(snapshotName))],
    Triage.Review, "tool_limit", []);
await Check("Recover from one temporary service error",
    [new(HttpStatusCode.ServiceUnavailable), Assistant("", Tool(snapshotName), Tool(policyName)), Assistant("monitor")],
    Triage.Monitor, "ok", [snapshotName, policyName], retries: 1);
await Check("Hand off when the service stays unavailable",
    [new(HttpStatusCode.ServiceUnavailable), new(HttpStatusCode.ServiceUnavailable)],
    Triage.Review, "http_503", [], retries: 1);
await Check("Hand off on malformed JSON",
    [new(HttpStatusCode.OK) { Content = new StringContent("{") }],
    Triage.Review, "invalid_response", []);

Console.WriteLine($"{completed} protocol checks passed.");

async Task<List<JsonElement>> Check(string name, HttpResponseMessage[] responses, string action,
    string status, string[] tools, int retries = 0, bool disableThinking = false)
{
    using var handler = new ScriptedHandler(responses);
    using var client = new HttpClient(handler) { BaseAddress = new Uri("http://localhost/") };
    var decision = await new OllamaTriage(client, "test-model", policy, disableThinking).RunAsync(sample);
    Require(decision.Action == action && decision.Status == status, $"{name} returned {decision}.");
    Require(decision.Retries == retries && decision.ToolTrace.SequenceEqual(tools), $"{name} produced the wrong trace.");
    Require(handler.Requests.Count == responses.Length, $"{name} used an unexpected number of requests.");
    completed++;
    Console.WriteLine($"PASS  {name}");
    return handler.Requests;
}

static void Require(bool condition, string message)
{
    if (!condition) throw new InvalidOperationException(message);
}

static object Tool(string name, object? arguments = null) =>
    new { function = new { name, arguments = arguments ?? new Dictionary<string, object>() } };

static HttpResponseMessage Assistant(string content, params object[] calls) => new(HttpStatusCode.OK)
{
    Content = JsonContent.Create(new { message = new { role = "assistant", content, tool_calls = calls } })
};

internal sealed class ScriptedHandler(HttpResponseMessage[] responses) : HttpMessageHandler
{
    public List<JsonElement> Requests { get; } = [];

    protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellation)
    {
        if (request.Method != HttpMethod.Post || request.RequestUri?.AbsolutePath != "/api/chat")
            throw new InvalidOperationException("The adapter called an unexpected endpoint.");
        if (Requests.Count == responses.Length)
            throw new InvalidOperationException("The adapter sent an unexpected extra request.");
        Requests.Add(await request.Content!.ReadFromJsonAsync<JsonElement>(cancellation));
        return responses[Requests.Count - 1];
    }
}
