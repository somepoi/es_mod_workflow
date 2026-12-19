using System.Diagnostics;
using System.Text;
using System.Text.Json;
using SteamKit2;
using SteamKit2.Internal;

if (args.Length != 3 || args[0] is not ("publish" or "validate"))
    throw new ArgumentException("Workshop publish|validate <bundle> <escu.py>");

var bundle = Path.GetFullPath(args[1]);
var json = new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower };
var item = ReadItem("item.json");
string[] escuKeys = [
    "PrevCharactersTags", "PrevGenresTags", "PrevModTypesTags", "PrevLikesDislikesTags",
    "PrevModerationTags", "LastTagsTimestampUpdated", "SingleLanguage"
];
Require(item.Appid == 331470, "Ожидался AppID Бесконечного лета");
var id = item.Publishedfileid;
var vdf = Path.Combine(bundle, "workshop.vdf");
var dryRun = args[0] == "validate";
using var session = new SteamSession();
var username = dryRun ? "" : Secret("STEAM_USERNAME");
var password = dryRun ? "" : Secret("STEAM_PASSWORD");
var guard = new SteamGuard(dryRun ? null : Environment.GetEnvironmentVariable("STEAM_SHARED_SECRET"));
var query = id != 0 && (!dryRun || item.PreviousTags == null);
if (!dryRun)
    await session.Login(username, password, guard);
else if (query)
    await session.LoginAnonymous();

var current = query ? await session.Details(id) : null;
await Prepare(new {
    publishedfileid = id,
    tags = current?.tags.Select(t => t.tag).ToArray() ?? (id != 0 ? item.PreviousTags : null) ?? [],
    key_values = current?.kvtags.Where(t => escuKeys.Contains(t.key)).ToDictionary(t => t.key, t => t.value)
        ?? new Dictionary<string, string>()
});
if (dryRun)
{
    Console.WriteLine("Пакет ESCU проверен без публикации.");
    return;
}

var created = id == 0;
id = await UploadContent();
Console.WriteLine($"Файлы загружены. Для обновлений укажите publishedfileid: {id}");
var update = new CMsgClientUCMUpdatePublishedFile {
    app_id = 331470, published_file_id = id, update_tags = true, allow_admin_tags = false
};
update.tags.AddRange(item.Tags!);
foreach (var key in escuKeys)
{
    update.removed_kvtags.Add(key);
    if (item.KeyValues![key].Length != 0)
        update.kvtags.Add(new() { key = key, value = item.KeyValues[key] });
}
await session.Update(update);
foreach (var (language, locale) in item.Localizations)
{
    await session.Update(new() {
        app_id = 331470, published_file_id = id, language = LanguageId(language),
        update_title = true, title = locale.Title, update_description = true, description = locale.Description
    });
}

for (int attempt = 0; ; attempt++)
{
    var actual = await session.Details(id);
    var actualTags = actual.tags.Where(t => !t.adminonly).Select(t => t.tag).ToHashSet();
    var expected = item.Tags!.Except(actual.tags.Where(t => t.adminonly).Select(t => t.tag));
    var fields = actual.kvtags.Where(t => escuKeys.Contains(t.key)).ToDictionary(t => t.key, t => t.value);
    if (actualTags.SetEquals(expected) && escuKeys.All(key =>
        fields.GetValueOrDefault(key, "") == item.KeyValues![key])) break;
    Require(attempt < 4, $"Steam не подтвердил теги и поля ESCU для {id}. Проверьте предмет перед повтором.");
    await Task.Delay(TimeSpan.FromSeconds(3));
}
if (created && item.Visibility != 2)
    await session.Update(new() {
        app_id = 331470, published_file_id = id, update_visibility = true, visibility = item.Visibility
    });
Console.WriteLine($"Публикация подтверждена: https://steamcommunity.com/sharedfiles/filedetails/?id={id}");

Item ReadItem(string name) =>
    JsonSerializer.Deserialize<Item>(File.ReadAllText(Path.Combine(bundle, name)), json)
    ?? throw new InvalidDataException("Нет данных о моде");

async Task Prepare(object state)
{
    var start = CleanProcess(OperatingSystem.IsWindows() ? "py" : "python3");
    if (OperatingSystem.IsWindows()) start.ArgumentList.Add("-3");
    start.ArgumentList.Add(args[2]);
    start.ArgumentList.Add("--bundle");
    start.ArgumentList.Add(bundle);
    start.RedirectStandardInput = true;
    start.StandardInputEncoding = new UTF8Encoding(false);
    using var process = Process.Start(start)!;
    await process.StandardInput.WriteAsync(JsonSerializer.Serialize(state));
    process.StandardInput.Close();
    await process.WaitForExitAsync();
    Require(process.ExitCode == 0, "Ошибка подготовки ESCU");
    item = ReadItem("submit.json");
    Require(item.Appid == 331470 && item.Publishedfileid == id && item.Visibility is >= 0 and <= 3,
            "Некорректная игра, ID или видимость");
    Require(File.Exists(Path.Combine(bundle, "build", ".tagsHistory"))
            && File.Exists(Path.Combine(bundle, Path.GetFileName(item.Previewfile))), "Неполный пакет Мастерской");
    Require(item.Tags != null && item.KeyValues != null && escuKeys.All(item.KeyValues.ContainsKey),
            "Нет метаданных ESCU");
    CheckText(item.Title, item.Description);
    Require(Encoding.UTF8.GetByteCount(item.Changenote) < 8000, "Слишком длинное описание изменений");
    foreach (var (language, locale) in item.Localizations)
    {
        Require(LanguageId(language) > 0, "Основной текст задаётся в title и README");
        CheckText(locale.Title, locale.Description);
    }
}

async Task<ulong> UploadContent()
{
    var start = CleanProcess(Environment.GetEnvironmentVariable("STEAMCMD") ?? "steamcmd");
    start.RedirectStandardInput = true;
    start.StandardInputEncoding = new UTF8Encoding(false);
    start.RedirectStandardOutput = true;
    start.RedirectStandardError = true;
    // Передаём вход через stdin, чтобы пароль не попал в аргументы процесса.
    var login = $"login {ConsoleArgument(username)} {ConsoleArgument(password)}";
    var upload = $"workshop_build_item {ConsoleArgument(vdf)}";
    if (guard.UsePhone)
        Console.WriteLine("Начинается отдельный вход SteamCMD. Проверьте второй запрос в приложении Steam.");
    else
        login += " " + await guard.GetDeviceCodeAsync(false);
    using var process = Process.Start(start)!;
    var stdout = process.StandardOutput.ReadToEndAsync();
    var stderr = process.StandardError.ReadToEndAsync();
    await process.StandardInput.WriteLineAsync("@ShutdownOnFailedCommand 1");
    await process.StandardInput.WriteLineAsync(login);
    await process.StandardInput.WriteLineAsync(upload);
    await process.StandardInput.WriteLineAsync("quit");
    process.StandardInput.Close();
    await process.WaitForExitAsync();
    // Ответ SteamCMD может содержать пароль.
    var output = await stdout + "\n" + await stderr;
    var resultId = KeyValue.LoadAsText(vdf)?["publishedfileid"].AsUnsignedLong() ?? 0;
    if (id == 0 && resultId != 0) Console.WriteLine($"Создан предмет, сохраните publishedfileid: {resultId}");
    Require(process.ExitCode == 0 && output.Contains("Success.") && !output.Contains("ERROR!")
            && resultId != 0 && (id == 0 || resultId == id),
            "SteamCMD не подтвердил загрузку. Проверьте вход, права и соглашение Мастерской перед повтором.");
    return resultId;
}

static string ConsoleArgument(string value)
{
    Require(!value.Any(char.IsControl) && !value.Contains('"'),
            "SteamCMD не поддерживает кавычки и управляющие символы в параметрах этого workflow.");
    return $"\"{value}\"";
}

static ProcessStartInfo CleanProcess(string name)
{
    var start = new ProcessStartInfo(name) { UseShellExecute = false };
    foreach (var key in new[] { "STEAM_USERNAME", "STEAM_PASSWORD", "STEAM_SHARED_SECRET" })
        start.Environment.Remove(key);
    return start;
}

static int LanguageId(string language)
{
    // Индексы Steam ELanguage.
    string[] languages = [
        "english", "german", "french", "italian", "koreana", "spanish", "schinese", "tchinese",
        "russian", "thai", "japanese", "portuguese", "polish", "danish", "dutch", "finnish",
        "norwegian", "swedish", "hungarian", "czech", "romanian", "turkish", "brazilian", "bulgarian",
        "greek", "ukrainian", "vietnamese", "latam", "sc_schinese", "indonesian"
    ];
    int index = Array.IndexOf(languages, language);
    Require(index >= 0, $"Неизвестный язык Steam: {language}");
    return index;
}

static string Secret(string name) => Environment.GetEnvironmentVariable(name) is { Length: > 0 } value
    ? value : throw new InvalidOperationException($"Не задан {name}");

static void CheckText(string title, string description)
{
    Require(!string.IsNullOrWhiteSpace(title) && Encoding.UTF8.GetByteCount(title) <= 128, "Проверьте заголовок");
    Require(Encoding.UTF8.GetByteCount(description) < 8000, "Слишком длинное описание предмета");
}

static void Require(bool ok, string reason)
{
    if (!ok) throw new InvalidOperationException(reason);
}

record Locale(string Title, string Description);
record Item(uint Appid, ulong Publishedfileid, string Title, string Description, string Changenote,
            int Visibility, string Previewfile, List<string>? Tags, Dictionary<string, string>? KeyValues,
            Dictionary<string, Locale> Localizations, string[]? PreviousTags);
