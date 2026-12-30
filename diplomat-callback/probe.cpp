#include "CallbackProbe.hpp"
#include <cassert>
#include <iostream>
#include <memory>
int main(){
    auto payload=std::make_shared<int>(4);
    int called=0;
    auto result=CallbackProbe::apply([&](int32_t x){++called;return x+*payload;},5);
    assert(result==9 && called==1);
    auto twice=CallbackProbe::twice([payload,&called](int32_t x){++called;return x+*payload;},5);
    assert(twice==13 && called==3);
    assert(payload.use_count()==1);
    std::cout<<"PASS_DIPLOMAT_GENERATED_CPP_CALLBACK return values, repeated invocation and captured ownership release"<<std::endl;
}
