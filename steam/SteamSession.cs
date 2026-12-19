using System.Buffers.Binary;
using System.Security.Cryptography;
using SteamKit2;
using SteamKit2.Authentication;
using SteamKit2.Internal;

// Разные LoginID позволяют SteamCMD и SteamKit работать одновременно.
sealed class SteamSession : ClientMsgHandler, IDisposable
{
    readonly SteamClient steam = new();
    readonly SteamUser user;
    readonly PublishedFile published;
    TaskCompletionSource<CMsgClientUCMUpdatePublishedFileResponse>? pending;
    JobID? job;

    public SteamSession()
    {
        steam.AddHandler(this);
        user = steam.GetHandler<SteamUser>()!;
        published = steam.GetHandler<SteamUnifiedMessages>()!.CreateService<PublishedFile>();
    }

    public async Task LoginAnonymous()
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(45));
        steam.Connect();
        await WaitFor<SteamClient.ConnectedCallback>(timeout.Token);
        user.LogOnAnonymous();
        Check((await WaitFor<SteamUser.LoggedOnCallback>(timeout.Token)).Result);
    }

    public async Task Login(string username, string password, SteamGuard guard)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(2));
        steam.Connect();
        await WaitFor<SteamClient.ConnectedCallback>(timeout.Token);
        var device = $"ES Workshop {Convert.ToHexString(RandomNumberGenerator.GetBytes(4))}";
        if (guard.UsePhone) Console.WriteLine($"Имя устройства для входа SteamKit2: {device}");
        var auth = await steam.Authentication.BeginAuthSessionViaCredentialsAsync(new AuthSessionDetails {
            Username = username, Password = password, IsPersistentSession = false, Authenticator = guard,
            DeviceFriendlyName = device
        }).WaitAsync(timeout.Token);
        var result = await auth.PollingWaitForResultAsync(timeout.Token);
        if (guard.UsePhone && !guard.RequestedConfirmation)
            throw new InvalidOperationException("Steam не запросил подтверждение в приложении. Публикация остановлена.");
        user.LogOn(new SteamUser.LogOnDetails {
            Username = result.AccountName, AccessToken = result.RefreshToken,
            LoginID = (uint)RandomNumberGenerator.GetInt32(1, int.MaxValue)
        });
        Check((await WaitFor<SteamUser.LoggedOnCallback>(timeout.Token)).Result);
    }

    async Task<T> WaitFor<T>(CancellationToken token) where T : CallbackMsg
    {
        while (true)
        {
            var next = await steam.WaitForCallbackAsync(token);
            if (next is T result) return result;
            if (next is SteamClient.DisconnectedCallback or SteamUser.LoggedOffCallback)
                throw new IOException("Steam закрыл соединение при входе");
        }
    }

    public async Task<PublishedFileDetails> Details(ulong id)
    {
        var request = new CPublishedFile_GetDetails_Request {
            publishedfileids = { id }, includetags = true, includekvtags = true
        };
        var response = await published.GetDetails(request);
        Check(response.Result);
        var details = response.Body.publishedfiledetails.Single();
        Check((EResult)details.result);
        if (details.publishedfileid != id || details.consumer_appid != 331470)
            throw new InvalidDataException("Проверьте ID предмета и игры");
        return details;
    }

    public async Task Update(CMsgClientUCMUpdatePublishedFile body)
    {
        if (!steam.IsConnected) throw new IOException("Соединение со Steam потеряно");
        var message = new ClientMsgProtobuf<CMsgClientUCMUpdatePublishedFile>(EMsg.ClientUCMUpdatePublishedFile) {
            SourceJobID = steam.GetNextJobID(), Body = body
        };
        pending = new(TaskCreationOptions.RunContinuationsAsynchronously);
        job = message.SourceJobID;
        steam.Send(message);
        var response = await pending.Task.WaitAsync(TimeSpan.FromMinutes(2));
        Check((EResult)response.eresult);
        if (response.needs_workshop_legal_agreement_acceptance)
            throw new InvalidOperationException("Примите https://steamcommunity.com/sharedfiles/workshoplegalagreement");
    }

    public override void HandleMsg(IPacketMsg packet)
    {
        if (packet.MsgType == EMsg.ClientUCMUpdatePublishedFileResponse && packet.TargetJobID == job)
            pending?.TrySetResult(new ClientMsgProtobuf<CMsgClientUCMUpdatePublishedFileResponse>(packet).Body);
    }

    static void Check(EResult result)
    {
        if (result != EResult.OK) throw new InvalidOperationException($"Steam: {result}");
    }

    public void Dispose() => steam.Disconnect();
}

sealed class SteamGuard(string? secret) : IAuthenticator
{
    long lastWindow = -1;
    public bool UsePhone => string.IsNullOrWhiteSpace(secret);
    public bool RequestedConfirmation { get; private set; }

    public Task<bool> AcceptDeviceConfirmationAsync()
    {
        if (!UsePhone) return Task.FromResult(false);
        RequestedConfirmation = true;
        Console.WriteLine("SteamKit2 ждёт подтверждения входа в приложении Steam. Проверьте устройство и место входа.");
        return Task.FromResult(true);
    }

    public async Task<string> GetDeviceCodeAsync(bool previousCodeWasIncorrect)
    {
        if (UsePhone)
            throw new InvalidOperationException("Steam запросил код вместо подтверждения в приложении. Проверьте мобильный Steam Guard.");
        if (previousCodeWasIncorrect) throw new InvalidOperationException("Steam отклонил код Steam Guard");
        long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        // SteamCMD тратит часть окна кода на проверку установки.
        while (now / 30 == lastWindow || now % 30 >= 10)
        {
            await Task.Delay(TimeSpan.FromSeconds(31 - now % 30));
            now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        }
        lastWindow = now / 30;
        byte[] counter = new byte[8];
        BinaryPrimitives.WriteInt64BigEndian(counter, lastWindow);
        var digest = HMACSHA1.HashData(Convert.FromBase64String(secret!), counter);
        int value = BinaryPrimitives.ReadInt32BigEndian(digest.AsSpan(digest[^1] & 15)) & int.MaxValue;
        const string alphabet = "23456789BCDFGHJKMNPQRTVWXY";
        var code = new char[5];
        for (int i = 0; i < code.Length; i++)
        {
            code[i] = alphabet[value % alphabet.Length];
            value /= alphabet.Length;
        }
        return new string(code);
    }

    public Task<string> GetEmailCodeAsync(string email, bool previousCodeWasIncorrect) =>
        throw new InvalidOperationException("Вход по коду из почты не поддерживается. Используйте мобильный Steam Guard.");
}
