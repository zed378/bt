//+------------------------------------------------------------------+
//| OrderExecutor.mqh — eksekusi order market dengan SL/TP           |
//+------------------------------------------------------------------+

//+------------------------------------------------------------------+
//| Pilih filling mode yang didukung simbol                          |
//+------------------------------------------------------------------+
ENUM_ORDER_TYPE_FILLING GetFillingMode()
{
   long filling = SymbolInfoInteger(_Symbol, SYMBOL_FILLING_MODE);
   if((filling & SYMBOL_FILLING_IOC) != 0)
      return ORDER_FILLING_IOC;
   if((filling & SYMBOL_FILLING_FOK) != 0)
      return ORDER_FILLING_FOK;
   return ORDER_FILLING_RETURN;
}

//+------------------------------------------------------------------+
//| Buka posisi market dengan SL/TP wajib                            |
//| Return ticket order, atau 0 jika gagal                          |
//+------------------------------------------------------------------+
ulong ExecuteMarket(const ENUM_ORDER_TYPE type, const double lot,
                    const double sl, const double tp, const string comment)
{
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick))
   {
      Print("ExecuteMarket: SymbolInfoTick gagal, error ", GetLastError());
      return 0;
   }

   MqlTradeRequest request;
   MqlTradeResult result;
   ZeroMemory(request);
   ZeroMemory(result);

   request.action       = TRADE_ACTION_DEAL;
   request.symbol       = _Symbol;
   request.volume       = lot;
   request.type         = type;
   request.type_filling = GetFillingMode();
   request.price        = (type == ORDER_TYPE_BUY) ? tick.ask : tick.bid;
   request.sl           = sl;
   request.tp           = tp;
   request.deviation    = 20;
   request.magic        = MAGIC_NUMBER;
   request.comment      = comment;

   if(!OrderSend(request, result))
   {
      Print("ExecuteMarket: OrderSend gagal, error ", GetLastError(),
            " retcode ", result.retcode, " '", result.comment, "'");
      return 0;
   }
   if(result.retcode != TRADE_RETCODE_DONE && result.retcode != TRADE_RETCODE_PLACED)
   {
      Print("ExecuteMarket: order ditolak, retcode ", result.retcode,
            " '", result.comment, "'");
      return 0;
   }
   return result.deal;
}

//+------------------------------------------------------------------+
//| Tutup posisi berdasarkan ticket                                  |
//+------------------------------------------------------------------+
bool ClosePosition(const ulong ticket)
{
   if(!PositionSelectByTicket(ticket))
   {
      Print("ClosePosition: PositionSelectByTicket gagal untuk #", ticket);
      return false;
   }
   ENUM_POSITION_TYPE ptype = (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE);
   double volume = PositionGetDouble(POSITION_VOLUME);

   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick))
      return false;

   MqlTradeRequest request;
   MqlTradeResult result;
   ZeroMemory(request);
   ZeroMemory(result);

   request.action       = TRADE_ACTION_DEAL;
   request.position     = ticket;
   request.symbol       = PositionGetString(POSITION_SYMBOL);
   request.volume       = volume;
   request.type         = (ptype == POSITION_TYPE_BUY) ? ORDER_TYPE_SELL : ORDER_TYPE_BUY;
   request.price        = (ptype == POSITION_TYPE_BUY) ? tick.bid : tick.ask;
   request.deviation    = 20;
   request.magic        = MAGIC_NUMBER;
   request.type_filling = GetFillingMode();

   if(!OrderSend(request, result))
   {
      Print("ClosePosition: OrderSend gagal, error ", GetLastError());
      return false;
   }
   return (result.retcode == TRADE_RETCODE_DONE || result.retcode == TRADE_RETCODE_PLACED);
}