#include <cassert>
#include <iostream>
#include "Counter.hpp"
int main(){
  auto c=Counter::create(3);
  assert(c->get()==3);
  int called=0;
  auto n=c->call([&](int64_t x){called++;return x+4;});
  assert(n==7 && called==1);
  std::cout<<"PASS Diplomat C++ generated callback and RAII"<<std::endl;
}
