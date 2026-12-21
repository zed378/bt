//+------------------------------------------------------------------+
//| TradingBot.mq5 — Expert Advisor hybrid                           |
//| Otak: Python (LLM + fallback) menulis signals.json               |
//| Otot: EA ini membaca sinyal, mengeksekusi order dengan SL/TP,    |
//|       dan punya fallback MQL5 sendiri jika Python mati.          |
//+------------------------------------------------------------------+
#property copyright "bot-trading-v1"
#property version   "1.00"
#property description "Hybrid trading bot: Python LLM signals + MQL5 fallback"

#include "Include/Common.mqh"
#include "Include/SignalConsumer.mqh"
#include "Include/RiskManager.mqh"
#include "Include/OrderExecutor.mqh"
#include "Include/FallbackExecutor.mqh"
#include "Include/Heartbeat.mqh"

//--- input parameter
input double InpLotSize           = 0.01;   // Lot size per order
input int    InpMaxPositions      = 1;      // Maksimum posisi terbuka (simbol ini)
input int    InpStaleSeconds      = 120;    // Sinyal lebih tua dari ini diabaikan
input int    InpPythonDeadSeconds = 30;     // Heartbeat lebih tua dari ini => Python mati
input double InpFallbackSLPips    = 50;     // SL fallback (pips)
input double InpFallbackTPPips    = 100;    // TP fallback (pips)
input double InpPipSize          = 0.0;     // Ukuran pip (0 = deteksi otomatis dari digit)

//--- state global
long   g_last_signal_ts   = 0;      // timestamp_unix sinyal terakhir yang diproses
bool   g_python_was_alive = true;
datetime g_last_fallback_bar = 0;   // dedupe fallback per bar baru

//+------------------------------------------------------------------+
int OnInit()
{
   if(!FallbackInit())
   {
      Print("TradingBot: init fallback gagal — EA berhenti");
      return INIT_FAILED;
   }
   EventSetTimer(5);
   Print("TradingBot initialized. Mode: hybrid (Python LLM + MQL5 fallback)");
   return INIT_SUCCEEDED;
}

//+------------------------------------------------------------------+
void OnDeinit(const int reason)
{
   EventKillTimer();
   FallbackDeinit();
}

//+------------------------------------------------------------------+
void OnTick()
{
   // tidak ada logika di sini; semua lewat OnTimer agar tidak bergantung pada tick
}

//+------------------------------------------------------------------+
void OnTimer()
{
   bool python_alive = IsPythonAlive(InpPythonDeadSeconds);

   if(g_python_was_alive && !python_alive)
      Print("HEARTBEAT LOST: Python tidak merespon — beralih ke mode fallback MQL5");
   if(!g_python_was_alive && python_alive)
      Print("HEARTBEAT OK: Python hidup kembali — kembali memakai sinyal LLM");
   g_python_was_alive = python_alive;

   if(python_alive)
      ProcessPythonSignal();
   else
      ProcessFallback();
}

//+------------------------------------------------------------------+
//| Baca dan proses sinyal dari Python (sekali per sinyal)           |
//+------------------------------------------------------------------+
void ProcessPythonSignal()
{
   TradeSignal sig;
   if(!ReadSignal(sig))
      return;
   if(sig.timestamp_unix <= g_last_signal_ts)
      return; // sinyal lama, sudah diproses
   if(!IsSignalFresh(sig, InpStaleSeconds))
   {
      g_last_signal_ts = sig.timestamp_unix;
      Print("Sinyal kedaluwarsa diabaikan (umurnya > ", InpStaleSeconds, " detik)");
      return;
   }
   g_last_signal_ts = sig.timestamp_unix;
   HandleSignal(sig);
}

//+------------------------------------------------------------------+
//| Eksekusi sinyal buy/sell dari Python                             |
//+------------------------------------------------------------------+
void HandleSignal(const TradeSignal &sig)
{
   Print("Sinyal diterima: ", sig.signal, " conf=", DoubleToString(sig.confidence, 2),
         " src=", sig.source, " — ", sig.reasoning);

   if(sig.signal == "hold")
      return;

   ENUM_ORDER_TYPE want = (sig.signal == "buy") ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;

   // tutup posisi berlawanan jika ada (reversal)
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if((ulong)PositionGetInteger(POSITION_MAGIC) != MAGIC_NUMBER)
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      ENUM_POSITION_TYPE ptype = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
      bool opposite = (want == ORDER_TYPE_BUY && ptype == POSITION_TYPE_SELL) ||
                      (want == ORDER_TYPE_SELL && ptype == POSITION_TYPE_BUY);
      if(opposite && ClosePosition(ticket))
         Print("Posisi berlawanan #", ticket, " ditutup karena sinyal reversal");
   }

   if(CountOpenPositions(MAGIC_NUMBER) >= InpMaxPositions)
   {
      Print("Batas posisi tercapai (", InpMaxPositions, ") — order baru dilewati");
      return;
   }

   // SL/TP wajib ada (anti naked order)
   if(sig.stop_loss <= 0.0 || sig.take_profit <= 0.0)
   {
      Print("Sinyal tanpa SL/TP valid — order ditolak");
      return;
   }

   double lot = NormalizeLot(InpLotSize);
   if(lot <= 0.0 || !CheckLotSize(lot, want, sig.price))
   {
      Print("Risk check gagal — order dilewati");
      return;
   }

   ulong deal = ExecuteMarket(want, lot,
                              NormalizeDouble(sig.stop_loss, _Digits),
                              NormalizeDouble(sig.take_profit, _Digits),
                              "LLM:" + sig.source);
   if(deal > 0)
      Print("Order terbuka: deal #", deal, " ", sig.signal, " lot=", DoubleToString(lot, 2));
}

//+------------------------------------------------------------------+
//| Fallback MQL5: aktif hanya saat Python mati, maks 1x per bar     |
//+------------------------------------------------------------------+
void ProcessFallback()
{
   datetime current_bar = iTime(_Symbol, PERIOD_CURRENT, 0);
   if(current_bar == g_last_fallback_bar)
      return; // sudah bertindak pada bar ini

   if(CountOpenPositions(MAGIC_NUMBER) >= InpMaxPositions)
   {
      g_last_fallback_bar = current_bar;
      return;
   }

   int decision = FallbackDecision();
   g_last_fallback_bar = current_bar;
   if(decision == 0)
      return;

   double pip = (InpPipSize > 0.0) ? InpPipSize : GetPipSize();
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick))
      return;

   ENUM_ORDER_TYPE type = (decision == 1) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double sl, tp;
   if(decision == 1)
   {
      sl = tick.ask - InpFallbackSLPips * pip;
      tp = tick.ask + InpFallbackTPPips * pip;
   }
   else
   {
      sl = tick.bid + InpFallbackSLPips * pip;
      tp = tick.bid - InpFallbackTPPips * pip;
   }

   double lot = NormalizeLot(InpLotSize);
   if(lot <= 0.0 || !CheckLotSize(lot, type, tick.ask))
   {
      Print("Fallback: risk check gagal — order dilewati");
      return;
   }

   ulong deal = ExecuteMarket(type, lot,
                              NormalizeDouble(sl, _Digits),
                              NormalizeDouble(tp, _Digits),
                              "MQL5-fallback");
   if(deal > 0)
      Print("Fallback order terbuka: deal #", deal, " ", (decision == 1 ? "buy" : "sell"));
}
//+------------------------------------------------------------------+