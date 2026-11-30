#pragma once

#include <cstdint>
#include <string>

namespace CoreAPI
{
    struct ReadyCheckInfo
    {
        bool        pending;
        bool        answered;
        bool        ready;
        bool        byPlayer;
        bool        warned;
        std::string initiatorName;
        uint64_t    startedAtMs;
        uint64_t    durationMs;
    };

    enum class ReadyCheckResult
    {
        Ok,
        NotInWorld,
        NoReadyCheck,
        OwnReadyCheck,
        AlreadyAnswered,
        Failed
    };

    namespace ReadyCheck
    {
        ReadyCheckInfo   Get();
        uint64_t         TimeLeftMs(const ReadyCheckInfo& info, uint64_t nowMs);
        void             SetStarted(const std::string& initiatorName, bool byPlayer, uint64_t startedAtMs, uint64_t durationMs);
        bool             SetAnswered(bool ready);
        bool             MarkWarned();
        ReadyCheckInfo   SetFinished();

        ReadyCheckResult Confirm(bool ready);
    }
}
