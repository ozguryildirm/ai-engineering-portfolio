using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace QueueTriage;

public sealed class OllamaTriage(HttpClient client, string model, string runbook, bool disableThinking = false)
{
    private const string SnapshotTool = "get_queue_snapshot";
    private const string RunbookTool = "read_triage_policy";
    private const int MaxRequests = 4;
    private const int MaxToolCalls = 4;

    private static readonly object[] Tools =
    [
        DescribeTool(SnapshotTool, "Read the measurements for the current queue sample."),
        DescribeTool(RunbookTool, "Read the decision table for this service.")
    ];

    public async Task<Decision> RunAsync(QueueSnapshot snapshot, CancellationToken cancellation = default)
    {
        List<object> messages =
        [
            new { role = "system", content = "You are a queue triage assistant. Read both tools, apply the first matching policy rule, and reply with exactly its recommendation code. Both tools take an empty argument object." },
            new { role = "user", content = "Triage the current queue sample." }
        ];
        var payload = new Dictionary<string, object>
        {
            ["model"] = model, ["messages"] = messages, ["tools"] = Tools,
            ["stream"] = false, ["options"] = new { temperature = 0 }
        };
        if (disableThinking)
            payload["think"] = false;

        var toolTrace = new List<string>();
        var retries = 0;
        Decision Finish(string action, string status) => new(action, status, toolTrace.ToArray(), retries);

        try
        {
            for (var request = 0; request < MaxRequests; request++)
            {
                using var response = await client.PostAsJsonAsync("api/chat", payload, cancellation);
                if (response.StatusCode == HttpStatusCode.ServiceUnavailable && retries == 0 && request + 1 < MaxRequests)
                {
                    retries++;
                    continue;
                }
                if (!response.IsSuccessStatusCode)
                    return Finish(Triage.Review, $"http_{(int)response.StatusCode}");

                var envelope = await response.Content.ReadFromJsonAsync<ChatResponse>(cancellation);
                if (envelope?.Message.ValueKind != JsonValueKind.Object)
                    return Finish(Triage.Review, "invalid_response");

                var message = envelope.Message.Deserialize<AssistantMessage>(JsonSerializerOptions.Web);
                if (message?.Role != "assistant")
                    return Finish(Triage.Review, "invalid_response");

                if (message.ToolCalls is not { Length: > 0 } calls)
                {
                    if (!toolTrace.Contains(SnapshotTool) || !toolTrace.Contains(RunbookTool))
                        return Finish(Triage.Review, "missing_evidence");
                    var action = message.Content?.Trim();
                    return Triage.IsAction(action) ? Finish(action!, "ok") : Finish(Triage.Review, "invalid_action");
                }

                if (calls.Length > MaxToolCalls - toolTrace.Count)
                    return Finish(Triage.Review, "tool_limit");

                messages.Add(envelope.Message);
                foreach (var call in calls)
                {
                    var function = call?.Function;
                    if (function?.Name is not (SnapshotTool or RunbookTool))
                        return Finish(Triage.Review, "tool_denied");
                    if (function.Arguments.ValueKind != JsonValueKind.Object || function.Arguments.EnumerateObject().Any())
                        return Finish(Triage.Review, "invalid_arguments");

                    var content = function.Name == SnapshotTool
                        ? JsonSerializer.Serialize(snapshot, JsonSerializerOptions.Web)
                        : runbook;
                    toolTrace.Add(function.Name);
                    messages.Add(new { role = "tool", tool_name = function.Name, content });
                }
            }
            return Finish(Triage.Review, "request_limit");
        }
        catch (HttpRequestException) { return Finish(Triage.Review, "connection_error"); }
        catch (OperationCanceledException) when (!cancellation.IsCancellationRequested) { return Finish(Triage.Review, "timeout"); }
        catch (JsonException) { return Finish(Triage.Review, "invalid_response"); }
    }

    private static object DescribeTool(string name, string description) => new
    {
        type = "function",
        function = new
        {
            name, description,
            parameters = new { type = "object", properties = new Dictionary<string, object>(), additionalProperties = false }
        }
    };

    private sealed record ChatResponse(JsonElement Message);
    private sealed record AssistantMessage(string? Role, string? Content,
        [property: JsonPropertyName("tool_calls")] ToolCall?[]? ToolCalls);
    private sealed record ToolCall(ToolFunction? Function);
    private sealed record ToolFunction(string? Name, JsonElement Arguments);
}
