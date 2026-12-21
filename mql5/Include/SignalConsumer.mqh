//+------------------------------------------------------------------+
//| SignalConsumer.mqh — baca dan validasi signals.json dari Python  |
//+------------------------------------------------------------------+
struct TradeSignal
{
   string signal;          // "buy" | "sell" | "hold"
   double price;
   double stop_loss;
   double take_profit;
   double confidence;
   string source;          // "llm" | "fallback"
   long   timestamp_unix;
   string reasoning;
};

//+------------------------------------------------------------------+
//| Baca signals.json dan isi struct TradeSignal                     |
//| Return false jika file tidak ada / tidak valid                   |
//+------------------------------------------------------------------+
bool ReadSignal(TradeSignal &out_signal)
{
   string content;
   if(!ReadSharedFile(SIGNAL_FILE, content))
      return false;

   string sig = JsonGetString(content, "signal");
   if(sig != "buy" && sig != "sell" && sig != "hold")
   {
      Print("ReadSignal: nilai signal tidak valid: '", sig, "'");
      return false;
   }

   out_signal.signal         = sig;
   out_signal.price          = JsonGetDouble(content, "price");
   out_signal.stop_loss      = JsonGetDouble(content, "stop_loss");
   out_signal.take_profit    = JsonGetDouble(content, "take_profit");
   out_signal.confidence     = JsonGetDouble(content, "confidence");
   out_signal.source         = JsonGetString(content, "source");
   out_signal.timestamp_unix = JsonGetLong(content, "timestamp_unix");
   out_signal.reasoning      = JsonGetString(content, "reasoning");
   return true;
}

//+------------------------------------------------------------------+
//| Sinyal dianggap segar jika umurnya <= stale_seconds              |
//| (TimeGMT() dan timestamp_unix sama-sama epoch UTC)               |
//+------------------------------------------------------------------+
bool IsSignalFresh(const TradeSignal &s, const int stale_seconds)
{
   if(s.timestamp_unix <= 0)
      return false;
   long age = (long)TimeGMT() - s.timestamp_unix;
   return (age >= -5 && age <= stale_seconds); // toleransi skew jam 5 detik
}