//+------------------------------------------------------------------+
//| Common.mqh — konstanta bersama, helper JSON, dan helper file     |
//| Bot trading hybrid: Python (otak) + MQL5 EA (otot)               |
//+------------------------------------------------------------------+
#property copyright "bot-trading-v1"

#define SIGNAL_FILE            "signals.json"
#define HEARTBEAT_FILE         "heartbeat.json"
#define MAGIC_NUMBER           20261221

//--- waktu mati Python dianggap mati setelah ini detik (default; bisa dioverride input EA)
#define PYTHON_DEAD_SECONDS_DEFAULT 30

//--- parameter strategi fallback MQL5
#define FALLBACK_TIMEFRAME     PERIOD_M15
#define FALLBACK_FAST_MA       20
#define FALLBACK_SLOW_MA       50
#define FALLBACK_RSI_PERIOD    14
#define FALLBACK_RSI_OVERSOLD    30.0
#define FALLBACK_RSI_OVERBOUGHT  70.0

//+------------------------------------------------------------------+
//| Baca seluruh isi file teks dari folder Common Files MT5          |
//+------------------------------------------------------------------+
bool ReadSharedFile(const string filename, string &content)
{
   int handle = FileOpen(filename, FILE_READ | FILE_TXT | FILE_COMMON | FILE_SHARE_READ);
   if(handle == INVALID_HANDLE)
   {
      Print("ReadSharedFile: FileOpen '", filename, "' gagal, error ", GetLastError());
      return false;
   }
   content = FileReadString(handle);
   FileClose(handle);
   return true;
}

//+------------------------------------------------------------------+
//| Extract nilai string/number dari JSON flat berdasarkan key       |
//| Cukup untuk signals.json / heartbeat.json (objek datar, tanpa    |
//| nested object) yang ditulis oleh sisi Python.                    |
//+------------------------------------------------------------------+
string JsonGetValue(const string json, const string key)
{
   string search = "\"" + key + "\"";
   int pos = StringFind(json, search);
   if(pos < 0)
      return "";
   pos = StringFind(json, ":", pos + StringLen(search));
   if(pos < 0)
      return "";
   pos++;
   int len = StringLen(json);
   // lewati whitespace
   while(pos < len)
   {
      uchar c = (uchar)StringGetCharacter(json, pos);
      if(c == ' ' || c == '\t' || c == '\n' || c == '\r')
         pos++;
      else
         break;
   }
   if(pos >= len)
      return "";
   if(StringGetCharacter(json, pos) == '"')
   {
      int end = StringFind(json, "\"", pos + 1);
      if(end < 0)
         return "";
      return StringSubstr(json, pos + 1, end - pos - 1);
   }
   // nilai tanpa kutip: baca sampai koma / kurung kurawal / kurung siku
   int end = pos;
   while(end < len)
   {
      uchar c = (uchar)StringGetCharacter(json, end);
      if(c == ',' || c == '}' || c == ']')
         break;
      end++;
   }
   string value = StringSubstr(json, pos, end - pos);
   // rapikan spasi di ujung
   while(StringLen(value) > 0 && StringGetCharacter(value, StringLen(value) - 1) == ' ')
      value = StringSubstr(value, 0, StringLen(value) - 1);
   return value;
}

string JsonGetString(const string json, const string key)
{
   return JsonGetValue(json, key);
}

double JsonGetDouble(const string json, const string key)
{
   string v = JsonGetValue(json, key);
   if(v == "")
      return 0.0;
   return StringToDouble(v);
}

long JsonGetLong(const string json, const string key)
{
   string v = JsonGetValue(json, key);
   if(v == "")
      return 0;
   return StringToInteger(v);
}

//+------------------------------------------------------------------+
//| Ukuran pip otomatis dari digit simbol                            |
//| (3/5 digit => 10 * point; lainnya => point)                      |
//+------------------------------------------------------------------+
double GetPipSize()
{
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   if(digits == 3 || digits == 5)
      return point * 10.0;
   return point;
}