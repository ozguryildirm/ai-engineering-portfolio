using System.Diagnostics;
using System.Text.Json;
using QueueTriage;

const string usage = """
    Queue Triage
      triage <case-id> [depth|rules|ollama <model>] [--no-think]
      eval [depth|rules|ollama <model>] [--no-think] [--check]
    """;
if (args is [] or ["--help"])
{
    Console.WriteLine(usage);
    return 0;
}

bool evaluate = args[0] == "eval";
if (!evaluate && (args[0] != "triage" || args.Length < 2))
{
    Console.Error.WriteLine(usage);
    return 2;
}
var arguments = args[(evaluate ? 1 : 2)..];
bool check = arguments.Contains("--check");
bool disableThinking = arguments.Contains("--no-think");
var options = arguments.Where(arg => arg is not ("--check" or "--no-think")).ToArray();
string? mode = options switch
{
    [] or ["rules"] => "rules",
    ["depth"] => "depth",
    ["ollama", var name] when !string.IsNullOrWhiteSpace(name) => "ollama",
    _ => null
};
if (mode is null || (check && !evaluate) || (disableThinking && mode != "ollama"))
{
    Console.Error.WriteLine(usage);
    return 2;
}

var data = Path.Combine(AppContext.BaseDirectory, "data");
var json = new JsonSerializerOptions(JsonSerializerDefaults.Web) { WriteIndented = true };
var cases = JsonSerializer.Deserialize<TestCase[]>(File.ReadAllText(Path.Combine(data, "cases.json")), json) ?? [];
if (cases.Length == 0 || cases.Any(c => c.Snapshot is null || string.IsNullOrWhiteSpace(c.Id) || !Triage.IsAction(c.Expected))
    || cases.DistinctBy(c => c.Id).Count() != cases.Length)
{
    Console.Error.WriteLine("The case set must contain unique IDs, snapshots and valid reference decisions.");
    return 2;
}
using var client = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false })
{
    BaseAddress = new Uri("http://127.0.0.1:11434/"),
    Timeout = TimeSpan.FromSeconds(60)
};
var model = mode == "ollama" ? options[1] : null;
var thinking = model is null ? null : disableThinking ? "off" : "model_default";
var agent = model is null ? null : new OllamaTriage(client, model, File.ReadAllText(Path.Combine(data, "runbook.md")), disableThinking);

Task<Decision> Decide(QueueSnapshot sample) => mode switch
{
    "depth" => Task.FromResult(Triage.DepthOnly(sample)),
    "rules" => Task.FromResult(Triage.ApplyRunbook(sample)),
    _ => agent!.RunAsync(sample)
};

if (!evaluate)
{
    var item = cases.FirstOrDefault(c => c.Id == args[1]);
    if (item is null)
    {
        Console.Error.WriteLine($"Unknown case. Available IDs include {string.Join(", ", cases.Select(c => c.Id))}.");
        return 2;
    }
    var decision = await Decide(item.Snapshot);
    Console.WriteLine(JsonSerializer.Serialize(new { item.Id, mode, model, thinking, item.Snapshot, decision }, json));
    return decision.Status == "ok" ? 0 : 1;
}

var results = new List<CaseResult>();
foreach (var item in cases)
{
    var started = Stopwatch.GetTimestamp();
    var decision = await Decide(item.Snapshot);
    results.Add(new(item.Id, item.Expected, decision, Math.Round(Stopwatch.GetElapsedTime(started).TotalMilliseconds, 2)));
}
var correct = results.Count(r => r.Correct);
var errors = results.Count(r => r.Decision.Status != "ok");
var reviewCases = results.Where(r => r.Expected == Triage.Review).ToArray();
Console.WriteLine(JsonSerializer.Serialize(new
{
    mode, model, thinking, total = results.Count, correct, errors,
    requiredReviews = reviewCases.Length, correctReviews = reviewCases.Count(r => r.Correct), results
}, json));
return errors > 0 || (check && correct != results.Count) ? 1 : 0;

internal sealed record CaseResult(string Id, string Expected, Decision Decision, double ElapsedMs)
{
    public bool Correct => Decision.Status == "ok" && Decision.Action == Expected;
}
