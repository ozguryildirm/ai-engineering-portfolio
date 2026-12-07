namespace QueueTriage;

public sealed record QueueSnapshot(int? Ready, int? Consumers, int? NewDeadLetters,
    int? OldestReadySeconds, int? SampleAgeSeconds);

public sealed record TestCase(string Id, QueueSnapshot Snapshot, string Expected);

public sealed record Decision(string Action, string Status, IReadOnlyList<string> ToolTrace, int Retries = 0)
{
    public static Decision Success(string action) => new(action, "ok", []);
}

public static class Triage
{
    public const string Review = "request_review";
    public const string DeadLetters = "inspect_dead_letters";
    public const string Consumers = "inspect_consumers";
    public const string Backlog = "investigate_backlog";
    public const string Monitor = "monitor";

    public static bool IsAction(string? action) =>
        action is Review or DeadLetters or Consumers or Backlog or Monitor;

    public static Decision DepthOnly(QueueSnapshot snapshot) =>
        Decision.Success(snapshot.Ready switch
        {
            null or < 0 => Review,
            >= 100 => Backlog,
            _ => Monitor
        });

    public static Decision ApplyRunbook(QueueSnapshot snapshot)
    {
        var action = snapshot switch
        {
            { Ready: null or < 0 } or { Consumers: null or < 0 }
                or { NewDeadLetters: null or < 0 } or { OldestReadySeconds: null or < 0 }
                or { SampleAgeSeconds: null or < 0 or > 120 } => Review,
            { NewDeadLetters: > 0 } => DeadLetters,
            { Ready: > 0, Consumers: 0 } => Consumers,
            { Ready: > 0, OldestReadySeconds: >= 300 } => Backlog,
            _ => Monitor
        };
        return Decision.Success(action);
    }
}
