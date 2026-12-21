//+------------------------------------------------------------------+
//| Heartbeat.mqh — deteksi liveness sisi Python                     |
//+------------------------------------------------------------------+

//+------------------------------------------------------------------+
//| Python dianggap hidup jika heartbeat.json ada dan               |
//| last_seen_unix umurnya <= dead_after_seconds                    |
//+------------------------------------------------------------------+
bool IsPythonAlive(const int dead_after_seconds)
{
   string content;
   if(!ReadSharedFile(HEARTBEAT_FILE, content))
      return false;

   long last_seen = JsonGetLong(content, "last_seen_unix");
   if(last_seen <= 0)
      return false;

   long age = (long)TimeGMT() - last_seen;
   return (age >= -5 && age <= dead_after_seconds); // toleransi skew jam 5 detik
}