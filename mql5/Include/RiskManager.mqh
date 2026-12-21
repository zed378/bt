//+------------------------------------------------------------------+
//| RiskManager.mqh — lot size, margin, dan batas posisi             |
//+------------------------------------------------------------------+

//+------------------------------------------------------------------+
//| Normalisasi lot ke kelipatan SYMBOL_VOLUME_STEP                  |
//+------------------------------------------------------------------+
double NormalizeLot(const double lot)
{
   double min_lot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double max_lot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double lot_step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(lot_step <= 0.0)
      lot_step = 0.01;
   double normalized = MathRound(lot / lot_step) * lot_step;
   if(normalized < min_lot)
      return 0.0;
   if(normalized > max_lot)
      normalized = max_lot;
   return normalized;
}

//+------------------------------------------------------------------+
//| Validasi lot: > 0, dalam rentang broker, margin cukup            |
//+------------------------------------------------------------------+
bool CheckLotSize(const double lot, const ENUM_ORDER_TYPE type, const double price)
{
   if(lot <= 0.0)
      return false;
   double min_lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double max_lot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   if(lot < min_lot || lot > max_lot)
   {
      Print("CheckLotSize: lot ", DoubleToString(lot, 2), " di luar rentang [",
            DoubleToString(min_lot, 2), ", ", DoubleToString(max_lot, 2), "]");
      return false;
   }
   return CheckMargin(type, lot, price);
}

//+------------------------------------------------------------------+
//| Cek margin bebas cukup (dengan buffer 10%)                       |
//+------------------------------------------------------------------+
bool CheckMargin(const ENUM_ORDER_TYPE type, const double lot, const double price)
{
   double margin = 0.0;
   if(!OrderCalcMargin(type, _Symbol, lot, price, margin))
   {
      Print("CheckMargin: OrderCalcMargin gagal, error ", GetLastError());
      return false;
   }
   double free_margin = AccountInfoDouble(ACCOUNT_MARGIN_FREE);
   if(margin >= free_margin * 0.9)
   {
      Print("CheckMargin: margin dibutuhkan ", DoubleToString(margin, 2),
            " melebihi 90% margin bebas ", DoubleToString(free_margin, 2));
      return false;
   }
   return true;
}

//+------------------------------------------------------------------+
//| Hitung posisi terbuka milik EA ini pada simbol aktif             |
//+------------------------------------------------------------------+
int CountOpenPositions(const ulong magic)
{
   int count = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0)
         continue;
      if((ulong)PositionGetInteger(POSITION_MAGIC) != magic)
         continue;
      if(PositionGetString(POSITION_SYMBOL) != _Symbol)
         continue;
      count++;
   }
   return count;
}