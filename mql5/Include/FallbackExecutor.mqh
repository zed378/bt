//+------------------------------------------------------------------+
//| FallbackExecutor.mqh — strategi fallback MQL5 (MA + RSI)         |
//| Berdiri sendiri tanpa Python; dipakai saat heartbeat mati.       |
//+------------------------------------------------------------------+
int g_fast_ma_handle = INVALID_HANDLE;
int g_slow_ma_handle = INVALID_HANDLE;
int g_rsi_handle     = INVALID_HANDLE;

//+------------------------------------------------------------------+
//| Inisialisasi handle indikator fallback                           |
//+------------------------------------------------------------------+
bool FallbackInit()
{
   g_fast_ma_handle = iMA(_Symbol, FALLBACK_TIMEFRAME, FALLBACK_FAST_MA, 0, MODE_SMA, PRICE_CLOSE);
   g_slow_ma_handle = iMA(_Symbol, FALLBACK_TIMEFRAME, FALLBACK_SLOW_MA, 0, MODE_SMA, PRICE_CLOSE);
   g_rsi_handle     = iRSI(_Symbol, FALLBACK_TIMEFRAME, FALLBACK_RSI_PERIOD, PRICE_CLOSE);
   if(g_fast_ma_handle == INVALID_HANDLE || g_slow_ma_handle == INVALID_HANDLE || g_rsi_handle == INVALID_HANDLE)
   {
      Print("FallbackInit: gagal membuat handle indikator");
      return false;
   }
   return true;
}

//+------------------------------------------------------------------+
//| Cleanup handle indikator                                         |
//+------------------------------------------------------------------+
void FallbackDeinit()
{
   if(g_fast_ma_handle != INVALID_HANDLE)
      IndicatorRelease(g_fast_ma_handle);
   if(g_slow_ma_handle != INVALID_HANDLE)
      IndicatorRelease(g_slow_ma_handle);
   if(g_rsi_handle != INVALID_HANDLE)
      IndicatorRelease(g_rsi_handle);
   g_fast_ma_handle = INVALID_HANDLE;
   g_slow_ma_handle = INVALID_HANDLE;
   g_rsi_handle     = INVALID_HANDLE;
}

//+------------------------------------------------------------------+
//| Keputusan fallback memakai bar yang sudah close (shift 1)        |
//| Return: 1 = buy, -1 = sell, 0 = hold                             |
//+------------------------------------------------------------------+
int FallbackDecision()
{
   double fast[], slow[], rsi[];
   if(CopyBuffer(g_fast_ma_handle, 0, 1, 2, fast) < 2)
      return 0;
   if(CopyBuffer(g_slow_ma_handle, 0, 1, 2, slow) < 2)
      return 0;
   if(CopyBuffer(g_rsi_handle, 0, 1, 2, rsi) < 2)
      return 0;

   // index 1 = bar terakhir yang sudah close
   double fast_last = fast[1];
   double slow_last = slow[1];
   double rsi_last  = rsi[1];

   if(rsi_last < FALLBACK_RSI_OVERSOLD && fast_last > slow_last)
      return 1;
   if(rsi_last > FALLBACK_RSI_OVERBOUGHT && fast_last < slow_last)
      return -1;
   return 0;
}